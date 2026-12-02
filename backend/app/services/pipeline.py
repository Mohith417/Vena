"""The restoration pipeline: detect -> inpaint -> confidence -> quality."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

import cv2
import numpy as np

from app.services import confidence as confidence_service
from app.services import quality as quality_service
from app.services.detection import DetectionResult, build_detector
from app.services.inpainting import build_inpainter, torch_device
from app.utils.images import (
    diff_image,
    ensure_mask,
    prepare_mask,
    render_confidence_heatmap,
    render_damage_overlay,
)

Report = Callable[[str, float], None]


def _noop(stage: str, progress: float) -> None:  # pragma: no cover - default
    pass


def _match_shape(array: np.ndarray, height: int, width: int) -> np.ndarray:
    """Force a backend output back to the input resolution.

    Some inpainting models pad their input; the mask, confidence map and
    before/after difference all require pixel-exact alignment.
    """
    if array.shape[:2] == (height, width):
        return array
    return cv2.resize(array, (width, height), interpolation=cv2.INTER_LINEAR)


@dataclass
class PipelineOutput:
    """All arrays and metrics produced for one restoration."""

    original: np.ndarray
    mask: np.ndarray
    overlay: np.ndarray
    restored: np.ndarray
    confidence: np.ndarray
    heatmap: np.ndarray
    difference: np.ndarray
    detection: DetectionResult
    inpaint_backend: str
    device: str
    quality_before: dict[str, float]
    quality_after: dict[str, float]
    confidence_summary: dict[str, float]
    damaged_pixels: int
    restored_pixels: int
    elapsed_seconds: float
    notes: list[str] = field(default_factory=list)


def run_pipeline(
    image: np.ndarray,
    provided_mask: np.ndarray | None = None,
    sensitivity: float = 0.5,
    report: Report | None = None,
) -> PipelineOutput:
    """Run the full restoration on an RGB uint8 image.

    ``provided_mask`` skips detection and lets the UI paint damage by hand.
    """
    report = report or _noop
    started = time.perf_counter()
    height, width = image.shape[:2]
    notes: list[str] = []

    report("Preparing image", 0.05)
    if provided_mask is not None:
        mask = ensure_mask(provided_mask, height, width)
        detection = DetectionResult(mask=mask, backend="manual", damage_ratio=float((mask > 0).mean()))
    else:
        report("Detecting damage", 0.12)
        detection = build_detector(None, sensitivity).detect(image)
        mask = detection.mask

    # Grow the mask a little: inpainting uses the surrounding pixels as
    # context, so a fringe of unmasked damage would bleed into the fill.
    margin = max(9, round(0.015 * max(height, width)))
    mask = prepare_mask(mask, margin)
    detection = replace(detection, mask=mask, damage_ratio=float((mask > 0).mean()))

    damaged_pixels = int((mask > 0).sum())
    if damaged_pixels == 0:
        notes.append("No damage was detected; the image was scored but not altered.")

    report("Reconstructing missing regions", 0.35)
    inpainter = build_inpainter(None)
    variants = [_match_shape(variant, height, width) for variant in inpainter.variants(image, mask)]
    restored = variants[0]

    report("Estimating restoration confidence", 0.78)
    confidence = confidence_service.build_confidence(mask, variants, (height, width))
    confidence_summary = confidence_service.summarise(confidence, mask)

    report("Scoring image quality", 0.9)
    quality_before = quality_service.assess(image)
    quality_after = quality_service.assess(restored)

    overlay = render_damage_overlay(image, mask)
    heatmap = render_confidence_heatmap(confidence)
    difference = diff_image(image, restored)
    restored_pixels = int(((restored != image).any(axis=2) & (mask > 0)).sum())

    report("Done", 1.0)
    return PipelineOutput(
        original=image,
        mask=mask,
        overlay=overlay,
        restored=restored,
        confidence=confidence,
        heatmap=heatmap,
        difference=difference,
        detection=detection,
        inpaint_backend=getattr(inpainter, "name", "unknown"),
        device=torch_device(),
        quality_before=quality_before,
        quality_after=quality_after,
        confidence_summary=confidence_summary,
        damaged_pixels=damaged_pixels,
        restored_pixels=restored_pixels,
        elapsed_seconds=round(time.perf_counter() - started, 2),
        notes=notes,
    )
