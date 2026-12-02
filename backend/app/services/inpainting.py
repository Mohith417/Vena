"""Inpainting backends.

``LamaInpainter`` wraps the pretrained Big-Lama model (Apache-2.0), which is the
quality reference for large missing regions. ``ClassicalInpainter`` is a
dependency-free, CPU-cheap fallback based on OpenCV so the API keeps working if
weights cannot be downloaded (offline builds, restricted networks).

Both backends expose ``variants()``: several plausible restorations whose
disagreement feeds the confidence heatmap.
"""

from __future__ import annotations

import logging

import cv2
import numpy as np

logger = logging.getLogger(__name__)


def torch_device() -> str:
    """Best available torch device as a string."""
    try:
        import torch

        return "cuda" if torch.cuda.is_available() else "cpu"
    except Exception:
        return "cpu"


class ClassicalInpainter:
    """OpenCV inpainting, fast enough for CPU-only hosts.

    Large regions are first approximated on a coarse pyramid so the fill has
    plausible structure, then refined at full resolution.
    """

    name = "classical"

    def _fill(self, image: np.ndarray, mask: np.ndarray, radius: int) -> np.ndarray:
        filled = cv2.inpaint(image, mask, radius, cv2.INPAINT_TELEA)
        return filled

    def inpaint(self, image: np.ndarray, mask: np.ndarray, radius: int | None = None) -> np.ndarray:
        if not np.any(mask):
            return image.copy()
        height, width = image.shape[:2]
        longest = max(height, width)
        radius = radius or max(3, round(longest * 0.008))
        coverage = float((mask > 0).mean())

        # For big holes, seed the region from a downscaled inpaint first.
        if coverage > 0.06:
            factor = 4 if longest >= 512 else 2
            small = cv2.resize(
                image, (max(1, width // factor), max(1, height // factor)), interpolation=cv2.INTER_AREA
            )
            small_mask = cv2.resize(
                mask,
                (max(1, width // factor), max(1, height // factor)),
                interpolation=cv2.INTER_NEAREST,
            )
            coarse = cv2.inpaint(small, small_mask, 7, cv2.INPAINT_TELEA)
            coarse = cv2.resize(coarse, (width, height), interpolation=cv2.INTER_CUBIC)
            base = np.where(mask[..., None] > 0, coarse, image)
        else:
            base = image.copy()

        result = self._fill(base, mask, radius)

        # Feather the seam so the fill blends into surrounding texture.
        blurred = cv2.GaussianBlur(result, (0, 0), 1.2)
        edge = cv2.dilate(mask, np.ones((5, 5), np.uint8)) - mask
        seam = cv2.GaussianBlur(edge.astype(np.float32) / 255.0, (0, 0), 1.5)
        blend = seam[..., None]
        return np.clip(result * (1 - blend) + blurred * blend, 0, 255).astype(np.uint8)

    def variants(self, image: np.ndarray, mask: np.ndarray) -> list[np.ndarray]:
        """Two restorations with different radii, used for uncertainty."""
        return [
            self.inpaint(image, mask, radius=3),
            self.inpaint(image, mask, radius=9),
        ]


class LamaInpainter:
    """Big-Lama inpainting via the ``simple-lama-inpainting`` wrapper."""

    name = "lama"

    def __init__(self) -> None:
        from simple_lama_inpainting import SimpleLama

        self.device = torch_device()
        self._model = SimpleLama(device=self.device)
        self._flip_labels: list[str] = []

    def inpaint(self, image: np.ndarray, mask: np.ndarray) -> np.ndarray:
        if not np.any(mask):
            return image.copy()
        result = self._model(image, mask)
        result = np.asarray(result, dtype=np.uint8)
        # LaMa pads the input to a multiple of 8 internally, so its output can
        # be a few pixels larger than the image. Crop back to the exact size;
        # otherwise the mask, confidence map and difference image cannot align.
        height, width = image.shape[:2]
        if result.shape[0] < height or result.shape[1] < width:
            result = cv2.resize(result, (width, height), interpolation=cv2.INTER_LINEAR)
        return np.ascontiguousarray(result[:height, :width])

    def variants(self, image: np.ndarray, mask: np.ndarray) -> list[np.ndarray]:
        """Test-time augmentation: original and mirrored inputs.

        Mirroring is a real second opinion for a CNN, and averaging them also
        reduces the model's own artefacts.
        """
        base = self.inpaint(image, mask)
        flipped = self.inpaint(np.fliplr(image).copy(), np.fliplr(mask).copy())
        return [base, np.fliplr(flipped).copy()]


def build_inpainter(backend: str | None):
    """Create the requested inpainter, preferring LaMa when available."""
    from app.config import settings

    choice = (backend or settings.inpaint_backend or "auto").lower()

    if choice in ("auto", "lama"):
        try:
            if not settings.allow_weight_download:
                raise RuntimeError("model downloads are disabled (ALLOW_WEIGHT_DOWNLOAD=false)")
            return LamaInpainter()
        except Exception as exc:
            if choice == "lama":
                raise RuntimeError(f"LaMa inpainting unavailable: {exc}") from exc
            logger.warning("LaMa unavailable (%s); falling back to classical inpainting", exc)

    return ClassicalInpainter()
