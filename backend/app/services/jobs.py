"""In-memory async job manager.

Restoration takes seconds on CPU, so requests never block: an upload creates a
job, a worker thread runs the pipeline, and the client polls for progress.
Results live in memory only and expire after ``JOB_TTL_SECONDS``; user images
are never written to disk.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import numpy as np

from app.config import settings
from app.services.pipeline import PipelineOutput, run_pipeline
from app.utils.images import to_png

logger = logging.getLogger(__name__)

MAX_JOBS_IN_MEMORY = 60

IMAGE_KINDS = ("original", "mask", "overlay", "restored", "confidence", "heatmap", "difference")


@dataclass
class Job:
    id: str
    created: float = field(default_factory=time.time)
    status: str = "queued"
    stage: str = "Queued"
    progress: float = 0.0
    error: str | None = None
    result: dict | None = None
    files: dict[str, bytes] = field(default_factory=dict)
    image_size: tuple[int, int] = (0, 0)
    mask_source: str = "detected"


_jobs: dict[str, Job] = {}
_lock = threading.Lock()
_executor = ThreadPoolExecutor(max_workers=max(1, settings.job_workers))


def _cleanup() -> None:
    cutoff = time.time() - settings.job_ttl_seconds
    with _lock:
        expired = [job_id for job_id, job in _jobs.items() if job.created < cutoff]
        for job_id in expired:
            del _jobs[job_id]
        # Keep memory bounded even under sustained traffic.
        if len(_jobs) > MAX_JOBS_IN_MEMORY:
            for job_id in sorted(_jobs, key=lambda j: _jobs[j].created)[: len(_jobs) - MAX_JOBS_IN_MEMORY]:
                del _jobs[job_id]


def _serialise(output: PipelineOutput) -> tuple[dict[str, bytes], dict]:
    files = {
        "original": to_png(output.original),
        "mask": to_png(output.mask),
        "overlay": to_png(output.overlay),
        "restored": to_png(output.restored),
        "confidence": to_png(output.confidence),
        "heatmap": to_png(output.heatmap),
        "difference": to_png(output.difference),
    }
    result = {
        "damage_percent": round(output.detection.damage_ratio * 100.0, 2),
        "damaged_pixels": output.damaged_pixels,
        "restored_pixels": output.restored_pixels,
        "mean_confidence": output.confidence_summary["mean_confidence"],
        "low_confidence_percent": output.confidence_summary["low_confidence_percent"],
        "quality": {
            "quality_before": output.quality_before["score"],
            "quality_after": output.quality_after["score"],
            "sharpness_before": output.quality_before["sharpness"],
            "sharpness_after": output.quality_after["sharpness"],
            "contrast_before": output.quality_before["contrast"],
            "contrast_after": output.quality_after["contrast"],
            "noise_before": output.quality_before["noise"],
            "noise_after": output.quality_after["noise"],
        },
        "inpaint_backend": output.inpaint_backend,
        "detection_backend": output.detection.backend,
        "device": output.device,
        "elapsed_seconds": output.elapsed_seconds,
    }
    return files, result


def _work(job: Job, image: np.ndarray, mask: np.ndarray | None, sensitivity: float) -> None:
    def report(stage: str, progress: float) -> None:
        job.stage = stage
        job.progress = max(0.0, min(1.0, progress))

    try:
        job.status = "running"
        output = run_pipeline(image, provided_mask=mask, sensitivity=sensitivity, report=report)
        files, result = _serialise(output)
        job.files = files
        job.result = result
        job.stage = "Done"
        job.progress = 1.0
        job.status = "done"
    except Exception as exc:
        logger.exception("Restoration job %s failed", job.id)
        job.status = "error"
        job.stage = "Failed"
        job.error = str(exc) or exc.__class__.__name__


def submit(
    image: np.ndarray,
    mask: np.ndarray | None = None,
    sensitivity: float = 0.5,
) -> Job:
    """Queue a restoration job and return it."""
    _cleanup()
    height, width = image.shape[:2]
    job = Job(
        id=uuid.uuid4().hex,
        image_size=(width, height),
        mask_source="provided" if mask is not None else "detected",
    )
    with _lock:
        _jobs[job.id] = job
    _executor.submit(_work, job, image, mask, sensitivity)
    return job


def get(job_id: str) -> Job | None:
    """Look up a job by id (None if unknown or expired)."""
    _cleanup()
    with _lock:
        return _jobs.get(job_id)


def delete(job_id: str) -> bool:
    """Forget a job immediately, discarding its images."""
    with _lock:
        return _jobs.pop(job_id, None) is not None
