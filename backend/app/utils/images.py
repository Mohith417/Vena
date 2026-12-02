"""Image decoding, encoding and visualisation helpers.

Everything here works on plain numpy arrays (RGB, uint8) so the services stay
free of PIL objects and are easy to test.
"""

from __future__ import annotations

import io

import cv2
import numpy as np
from PIL import Image, ImageOps

# Refuse decompression bombs before Pillow allocates memory for them.
Image.MAX_IMAGE_PIXELS = 40_000_000


def load_image(data: bytes, max_side: int) -> tuple[np.ndarray, tuple[int, int]]:
    """Decode bytes into an RGB uint8 array, fixing EXIF rotation.

    The longest side is capped to ``max_side`` to keep CPU inference bounded.
    Returns the array and the original (width, height).
    """
    with Image.open(io.BytesIO(data)) as opened:
        original_size = opened.size
        img = ImageOps.exif_transpose(opened)
        if img.mode not in ("RGB", "L") or img.mode == "L":
            img = img.convert("RGB")
        if max(img.size) > max_side:
            img.thumbnail((max_side, max_side), Image.LANCZOS)
        return np.asarray(img, dtype=np.uint8), original_size


def load_mask(data: bytes, width: int, height: int) -> np.ndarray:
    """Decode an uploaded mask into a uint8 array (255 = damaged).

    The mask is resized to the processed image size with nearest-neighbour
    sampling so painted regions stay hard-edged.
    """
    with Image.open(io.BytesIO(data)) as opened:
        mask = opened.convert("L")
    arr = np.asarray(mask, dtype=np.uint8)
    if arr.shape != (height, width):
        arr = cv2.resize(arr, (width, height), interpolation=cv2.INTER_NEAREST)
    return np.where(arr >= 96, 255, 0).astype(np.uint8)


def ensure_mask(mask: np.ndarray, height: int, width: int) -> np.ndarray:
    """Normalise any mask-like array to uint8 0/255 at the target size."""
    arr = np.asarray(mask)
    if arr.ndim == 3:
        arr = arr[..., 0]
    if arr.shape != (height, width):
        arr = cv2.resize(arr.astype(np.uint8), (width, height), interpolation=cv2.INTER_NEAREST)
    return np.where(arr > 0, 255, 0).astype(np.uint8)


def prepare_mask(mask: np.ndarray, margin: int) -> np.ndarray:
    """Close pinholes and grow the mask before inpainting.

    Inpainting models synthesise from the pixels *just outside* the mask. If a
    thin fringe of the damage itself stays unmasked, that fringe is treated as
    valid context and propagates into the fill (a bright torn edge produces a
    bright fill). A small margin also covers the soft penumbra of real damage.
    """
    if not np.any(mask):
        return mask
    closed = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)))
    if margin > 1:
        # A kernel of size N grows the mask by (N - 1) / 2 px, so build it from
        # the margin itself: the documented margin is a radius, not a diameter.
        size = 2 * margin + 1
        closed = cv2.dilate(closed, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size)))
    return closed


def to_png(array: np.ndarray) -> bytes:
    """Encode an RGB or grayscale numpy array as PNG bytes."""
    arr = np.asarray(array)
    if arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)
    mode = "RGB" if arr.ndim == 3 else "L"
    buf = io.BytesIO()
    Image.fromarray(arr, mode=mode).save(buf, format="PNG", optimize=False)
    return buf.getvalue()


def render_damage_overlay(image: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Original image with detected damage tinted red, for the UI/report."""
    overlay = image.copy()
    damaged = mask > 0
    if not damaged.any():
        return overlay
    tint = np.zeros_like(image)
    tint[..., 0] = 255
    overlay[damaged] = (
        0.45 * tint[damaged].astype(np.float32) + 0.55 * overlay[damaged].astype(np.float32)
    ).astype(np.uint8)
    return overlay


def render_confidence_heatmap(confidence: np.ndarray) -> np.ndarray:
    """Colourise a 0-255 confidence map: red = uncertain, blue = confident."""
    inverted = (255 - np.asarray(confidence, dtype=np.uint8)).astype(np.uint8)
    colored = cv2.applyColorMap(inverted, cv2.COLORMAP_JET)
    return cv2.cvtColor(colored, cv2.COLOR_BGR2RGB)


def diff_image(before: np.ndarray, after: np.ndarray) -> np.ndarray:
    """Absolute difference between two images, brightened for visibility."""
    delta = cv2.absdiff(before, after).astype(np.float32)
    return np.clip(delta * 3.0, 0, 255).astype(np.uint8)
