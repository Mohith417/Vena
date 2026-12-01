"""Restoration confidence.

Confidence is estimated per pixel from two independent sources of uncertainty:

1. Disagreement between several inpainting variants (test-time augmentation).
   Where the model cannot decide, restorations differ and confidence drops.
2. Depth inside the damaged region. A pixel surrounded by known content is
   well constrained; the centre of a large hole is mostly a guess.

The result is a 0-255 map where 255 is fully trusted, plus a summary used in
the report.
"""

from __future__ import annotations

import cv2
import numpy as np

LOW_CONFIDENCE = 140  # out of 255 (~55%)


def build_confidence(
    mask: np.ndarray, variants: list[np.ndarray], image_shape: tuple[int, int]
) -> np.ndarray:
    """Combine variant disagreement and distance-to-known-content."""
    height, width = image_shape
    damaged = mask > 0
    if not damaged.any():
        return np.full((height, width), 255, dtype=np.uint8)

    if len(variants) > 1:
        stack = np.stack([v.astype(np.float32) for v in variants], axis=0)
        disagreement = stack.std(axis=0).mean(axis=2)
    else:
        disagreement = np.zeros((height, width), dtype=np.float32)
    # 0-24 levels of disagreement maps to 0-1 uncertainty.
    variant_uncertainty = np.clip(disagreement / 24.0, 0.0, 1.0)

    # Distance from each damaged pixel to the nearest trusted (undamaged)
    # pixel: the deeper inside the hole, the less constrained the fill.
    distance = cv2.distanceTransform(damaged.astype(np.uint8), cv2.DIST_L2, 5)
    reach = max(8.0, 0.06 * max(height, width))
    depth_uncertainty = np.clip(distance / reach, 0.0, 1.0)

    uncertainty = np.clip(0.65 * depth_uncertainty + 0.35 * variant_uncertainty, 0.0, 1.0)
    confidence = np.where(damaged, (1.0 - uncertainty) * 255.0, 255.0)

    # Smooth only inside the damaged region for a readable heatmap.
    smoothed = cv2.GaussianBlur(confidence.astype(np.float32), (0, 0), 2.0)
    confidence = np.where(damaged, smoothed, confidence)
    return np.clip(confidence, 0, 255).astype(np.uint8)


def summarise(confidence: np.ndarray, mask: np.ndarray) -> dict[str, float]:
    """Mean confidence and low-confidence share over the restored pixels."""
    damaged = mask > 0
    if not damaged.any():
        return {"mean_confidence": 100.0, "low_confidence_percent": 0.0}
    values = confidence[damaged]
    return {
        "mean_confidence": round(float(values.mean() / 255.0 * 100.0), 1),
        "low_confidence_percent": round(float((values < LOW_CONFIDENCE).mean() * 100.0), 1),
    }
