"""Synthetic damage generation for supervised damage detection.

Real pairs of (damaged photo, damage mask) are rare and expensive, so training
uses clean photographs and applies realistic damage in code. Four families are
covered, matching the classical detector's assumptions:

* scratches and creases - thin bright/dark strokes,
* tears and holes       - filled polygons at the ends of the brightness range,
* stains                - soft coloured blobs,
* speckle noise         - dust and film grain.

Every function returns the damaged image and the exact ground-truth mask.
"""

from __future__ import annotations

import numpy as np
import cv2


def _random_point(rng: np.random.Generator, width: int, height: int) -> tuple[int, int]:
    return int(rng.integers(0, width)), int(rng.integers(0, height))


def add_scratches(
    image: np.ndarray, mask: np.ndarray, rng: np.random.Generator, count: int = 3
) -> None:
    """Thin strokes: the classic scratch/crease failure."""
    height, width = image.shape[:2]
    for _ in range(count):
        points = np.array(
            [
                _random_point(rng, width, height),
                _random_point(rng, width, height),
                _random_point(rng, width, height),
            ],
            dtype=np.int32,
        )
        brightness = 235 if rng.random() < 0.6 else 20
        color = (brightness, brightness, brightness)
        thickness = int(rng.integers(1, 4))
        cv2.polylines(image, [points], False, color, thickness, lineType=cv2.LINE_AA)
        cv2.polylines(mask, [points], False, 255, thickness + 1)


def add_holes(
    image: np.ndarray, mask: np.ndarray, rng: np.random.Generator, count: int = 1
) -> None:
    """Tears and lost paper: filled polygons, bright or black."""
    height, width = image.shape[:2]
    for _ in range(count):
        cx, cy = _random_point(rng, width, height)
        radius = int(rng.integers(max(6, min(height, width) // 40), max(12, min(height, width) // 8)))
        angles = np.sort(rng.uniform(0, 2 * np.pi, size=int(rng.integers(5, 9))))
        radii = radius * rng.uniform(0.6, 1.2, size=angles.size)
        points = np.stack(
            [cx + radii * np.cos(angles), cy + radii * np.sin(angles)], axis=1
        ).astype(np.int32)
        value = 250 if rng.random() < 0.7 else 8
        cv2.fillPoly(image, [points], (value, value, value))
        cv2.fillPoly(mask, [points], 255)


def add_stains(
    image: np.ndarray, mask: np.ndarray, rng: np.random.Generator, count: int = 1
) -> None:
    """Water stains, foxing and mould: soft coloured ellipses."""
    height, width = image.shape[:2]
    for _ in range(count):
        cx, cy = _random_point(rng, width, height)
        axes = (
            int(rng.integers(max(8, width // 12), max(16, width // 5))),
            int(rng.integers(max(6, height // 16), max(12, height // 6))),
        )
        angle = float(rng.uniform(0, 180))
        color = tuple(int(c) for c in rng.integers(0, 256, size=3))
        blob = np.zeros_like(image)
        cv2.ellipse(blob, (cx, cy), axes, angle, 0, 360, color, -1)
        blob = cv2.GaussianBlur(blob, (0, 0), sigmaX=max(3.0, axes[0] / 4))
        alpha = float(rng.uniform(0.25, 0.6))
        blended = image.astype(np.float32) * (1 - alpha) + blob.astype(np.float32) * alpha
        image[:] = np.clip(blended, 0, 255).astype(np.uint8)

        stain_mask = np.zeros_like(mask)
        cv2.ellipse(stain_mask, (cx, cy), axes, angle, 0, 360, 255, -1)
        mask[:] = np.maximum(mask, stain_mask)


def add_speckle(
    image: np.ndarray, mask: np.ndarray, rng: np.random.Generator, amount: float = 0.002
) -> None:
    """Dust and film grain."""
    height, width = image.shape[:2]
    count = max(1, int(height * width * amount))
    xs = rng.integers(0, width, size=count)
    ys = rng.integers(0, height, size=count)
    values = rng.choice([0, 255], size=count)
    image[ys, xs] = values[:, None]
    mask[ys, xs] = 255


def damage_image(
    clean: np.ndarray,
    rng: np.random.Generator | None = None,
    severity: float = 0.5,
) -> tuple[np.ndarray, np.ndarray]:
    """Return a damaged copy of ``clean`` and its single-channel mask."""
    rng = rng or np.random.default_rng()
    damaged = clean.copy()
    mask = np.zeros(clean.shape[:2], dtype=np.uint8)

    severity = float(np.clip(severity, 0.0, 1.0))
    if rng.random() < 0.9:
        add_scratches(damaged, mask, rng, count=int(rng.integers(1, 4)))
    if rng.random() < 0.5 + 0.4 * severity:
        add_holes(damaged, mask, rng, count=int(rng.integers(1, 3)))
    if rng.random() < 0.5:
        add_stains(damaged, mask, rng, count=int(rng.integers(1, 3)))
    if rng.random() < 0.3:
        add_speckle(damaged, mask, rng, amount=0.001 + 0.004 * severity)

    return damaged, mask
