"""Restoration, detection and job endpoints."""

from __future__ import annotations

import logging

from fastapi import APIRouter, File, Form, HTTPException, Request, Response, UploadFile

from app.config import settings
from app.models.schemas import JobCreated, JobResult, JobStatus
from app.services import jobs
from app.services.detection import build_detector
from app.utils.images import load_image, load_mask, to_png
from app.utils.ratelimit import SlidingWindowLimiter

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api", tags=["restore"])

ALLOWED_TYPES = {
    "image/jpeg",
    "image/jpg",
    "image/png",
    "image/webp",
    "image/bmp",
    "image/tiff",
}

_limiter = SlidingWindowLimiter(limit=settings.max_jobs_per_hour, window_seconds=3600)


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_limit(request: Request) -> None:
    if not settings.rate_limit_enabled:
        return
    key = _client_key(request)
    if not _limiter.allow(key):
        raise HTTPException(
            status_code=429,
            detail="Too many restorations. Please wait and try again.",
            headers={"Retry-After": str(_limiter.retry_after(key))},
        )


async def _read_upload(file: UploadFile) -> bytes:
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(415, "Unsupported file type. Use JPEG, PNG, WebP, BMP or TIFF.")
    data = await file.read()
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File too large (max {settings.max_upload_mb} MB).")
    if not data:
        raise HTTPException(400, "The uploaded file is empty.")
    return data


@router.post("/restore", response_model=JobCreated, status_code=202)
async def create_restoration(
    request: Request,
    file: UploadFile = File(..., description="Damaged image"),
    mask: UploadFile | None = File(None, description="Optional hand-painted mask"),
    sensitivity: float = Form(0.5),
) -> JobCreated:
    """Upload an image (and optional mask) and start a restoration job."""
    _enforce_limit(request)
    data = await _read_upload(file)
    try:
        image, _original_size = load_image(data, settings.max_side)
    except Exception as exc:
        raise HTTPException(400, "Could not read this image.") from exc

    provided_mask = None
    if mask is not None:
        mask_data = await mask.read()
        if not mask_data:
            raise HTTPException(400, "The uploaded mask is empty.")
        try:
            provided_mask = load_mask(mask_data, image.shape[1], image.shape[0])
        except Exception as exc:
            raise HTTPException(400, "Could not read the mask image.") from exc

    job = jobs.submit(image, provided_mask, sensitivity)
    return JobCreated(
        job_id=job.id,
        image_width=image.shape[1],
        image_height=image.shape[0],
        mask_source=job.mask_source,
    )


@router.post("/detect")
async def detect_mask(
    request: Request,
    file: UploadFile = File(..., description="Image to analyse"),
    sensitivity: float = Form(0.5),
) -> Response:
    """Return a damage mask PNG so the UI can preview or edit it."""
    _enforce_limit(request)
    data = await _read_upload(file)
    try:
        image, _ = load_image(data, settings.max_side)
    except Exception as exc:
        raise HTTPException(400, "Could not read this image.") from exc
    detection = build_detector(None, sensitivity).detect(image)
    return Response(
        content=to_png(detection.mask),
        media_type="image/png",
        headers={
            "X-Damage-Ratio": f"{detection.damage_ratio:.4f}",
            "X-Detector": detection.backend,
            "Cache-Control": "no-store",
        },
    )


@router.get("/jobs/{job_id}", response_model=JobStatus)
def job_status(job_id: str) -> JobStatus:
    """Poll a job for status, progress and, when done, its report."""
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found or expired.")
    result = JobResult(**job.result) if job.result else None
    return JobStatus(
        job_id=job.id,
        status=job.status,  # type: ignore[arg-type]
        stage=job.stage,
        progress=job.progress,
        error=job.error,
        result=result,
    )


@router.get("/jobs/{job_id}/images/{kind}")
def job_image(job_id: str, kind: str) -> Response:
    """Fetch one result image as PNG.

    ``kind`` is one of: original, mask, overlay, restored, confidence, heatmap,
    difference.
    """
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found or expired.")
    if kind not in jobs.IMAGE_KINDS or kind not in job.files:
        raise HTTPException(404, "Result not available.")
    return Response(
        content=job.files[kind],
        media_type="image/png",
        headers={"Cache-Control": "private, max-age=900"},
    )


@router.get("/jobs/{job_id}/report", response_model=JobResult)
def job_report(job_id: str) -> JobResult:
    """Return the full restoration report for a finished job."""
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "Job not found or expired.")
    if job.status == "error":
        raise HTTPException(409, job.error or "Restoration failed.")
    if job.result is None:
        raise HTTPException(409, f"Job is still {job.status}.")
    return JobResult(**job.result)


@router.delete("/jobs/{job_id}", status_code=204)
def delete_job(job_id: str) -> Response:
    """Discard a job and its images immediately."""
    if not jobs.delete(job_id):
        raise HTTPException(404, "Job not found or expired.")
    return Response(status_code=204)
