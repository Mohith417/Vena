"""Test configuration.

Tests must never download model weights or depend on the GPU, so the cheap
backends are selected before the application modules are imported.
"""

from __future__ import annotations

import os

os.environ.setdefault("INPAINT_BACKEND", "classical")
os.environ.setdefault("DETECTION_BACKEND", "heuristic")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("ALLOW_WEIGHT_DOWNLOAD", "false")
os.environ.setdefault("PRELOAD_MODELS", "false")

from dataclasses import dataclass

import numpy as np
import pytest


@dataclass
class Sample:
    clean: np.ndarray
    damaged: np.ndarray
    mask: np.ndarray  # ground-truth damage, 255 = damaged


def _photo_like(height: int = 192, width: int = 256, seed: int = 0) -> np.ndarray:
    """A smooth, textured, sepia-ish synthetic photograph."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:height, 0:width]
    base = 118 + 34 * np.sin(xx / 23.0) + 22 * np.cos(yy / 17.0)
    base += 12 * np.sin((xx + yy) / 9.0)
    noise = rng.integers(-5, 6, size=(height, width))
    luminance = np.clip(base + noise, 0, 255)
    image = np.dstack([luminance, luminance * 0.94, luminance * 0.82])
    return np.clip(image, 0, 255).astype(np.uint8)


@pytest.fixture()
def sample() -> Sample:
    """A photo with a bright torn hole and a dark scratch, plus its mask."""
    clean = _photo_like()
    damaged = clean.copy()
    mask = np.zeros(clean.shape[:2], dtype=np.uint8)

    # Torn, blown-out hole.
    damaged[62:104, 74:138] = 250
    mask[62:104, 74:138] = 255

    # Thin dark scratch.
    damaged[18:176, 198:203] = 12
    mask[18:176, 198:203] = 255

    return Sample(clean=clean, damaged=damaged, mask=mask)


@pytest.fixture()
def clean_image() -> np.ndarray:
    return _photo_like(seed=7)
