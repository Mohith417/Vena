"""No-reference image quality assessment.

Historical photographs have no clean ground truth, so quality must be judged
without a reference image. Instead of shipping another model, four explainable
sub-metrics are combined into one 0-100 score, which is cheap on CPU and easy to
display in a report:

* sharpness - variance of the Laplacian (focus, detail retention)
* contrast  - spread of luminance
* noise     - high-frequency residual measured in flat areas only
* exposure  - share of clipped highlights or crushed shadows
"""

from __future__ import annotations

import cv2
import numpy as np


def _sharpness(gray: np.ndarray) -> float:
    laplacian = cv2.Laplacian(gray, cv2.CV_32F, ksize=3)
    variance = float(laplacian.var())
    return 100.0 * variance / (variance + 150.0)


def _contrast(gray: np.ndarray) -> float:
    std = float(gray.std())
    return float(np.clip(std / 58.0 * 100.0, 0.0, 100.0))


def _noise(gray: np.ndarray) -> tuple[float, float]:
    median = cv2.medianBlur(gray, 3)
    residual = np.abs(gray - median)
    # Only trust flat areas: real edges also differ after median filtering.
    smooth = cv2.GaussianBlur(gray, (7, 7), 0)
    flat = np.abs(gray - smooth) < 6.0
    level = float(residual[flat].mean()) if flat.any() else float(residual.mean())
    score = 100.0 * float(np.exp(-level / 7.0))
    return score, level


def _exposure(gray: np.ndarray) -> float:
    clipped = float(((gray > 250) | (gray < 5)).mean())
    return 100.0 * (1.0 - min(1.0, clipped / 0.06))


def assess(image: np.ndarray) -> dict[str, float]:
    """Score an RGB image, returning the composite and its components."""
    if image.ndim == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY).astype(np.float32)
    else:
        gray = image.astype(np.float32)

    sharpness = _sharpness(gray)
    contrast = _contrast(gray)
    noise_score, noise_level = _noise(gray)
    exposure = _exposure(gray)

    score = 0.32 * sharpness + 0.26 * contrast + 0.24 * noise_score + 0.18 * exposure

    return {
        "score": round(float(np.clip(score, 0.0, 100.0)), 1),
        "sharpness": round(sharpness, 1),
        "contrast": round(contrast, 1),
        "noise": round(noise_score, 1),
        "noise_level": round(noise_level, 2),
        "exposure": round(exposure, 1),
    }
