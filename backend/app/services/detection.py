"""Damage detection.

Two interchangeable detectors share one interface:

``UnetDetector``
    A small U-Net trained on synthetic damage (see ``ml/training``). It is used
    only when a checkpoint is available locally or on the Hugging Face Hub.

``HeuristicDetector``
    A dependency-light classical detector that needs no checkpoint, so the API
    works out of the box and on CPU-only hosting. It combines three signals that
    match how historical photographs actually fail:

    1. thin scratches/creases - robust residual against a large local median,
    2. tears and holes        - flat, blown-out or crushed regions,
    3. stains/foxing          - coarse colour deviation without real edge detail.

    Thresholds use a robust dispersion estimate (MAD) rather than the standard
    deviation, because image statistics are dominated by real texture: a plain
    sigma threshold marks several percent of every photo as "damage".
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import cv2
import numpy as np

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DetectionResult:
    mask: np.ndarray  # uint8, 255 = damaged
    backend: str
    damage_ratio: float  # 0-1 share of damaged pixels


def _mad_sigma(values: np.ndarray) -> float:
    """Robust standard-deviation estimate (median absolute deviation)."""
    median = float(np.median(values))
    return 1.4826 * float(np.median(np.abs(values - median))) + 1e-6


def _keep_large_components(mask: np.ndarray, min_area_ratio: float, dilate: int = 0) -> np.ndarray:
    """Drop isolated specks so texture noise does not become "damage"."""
    min_area = max(12, int(mask.size * min_area_ratio))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    cleaned = np.zeros_like(mask)
    for index in range(1, count):
        if stats[index, cv2.CC_STAT_AREA] >= min_area:
            cleaned[labels == index] = 255
    if dilate > 1 and cleaned.any():
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (dilate, dilate))
        cleaned = cv2.dilate(cleaned, kernel, iterations=1)
    return cleaned


def _keep_thin_components(
    mask: np.ndarray, longest: int, min_length: float = 12.0, min_elongation: float = 10.0
) -> np.ndarray:
    """Keep only scratch-like components: long, narrow and clearly elongated.

    Faces and fabric contain strong edges too; without this filter eyes, lips
    and beadwork are "detected" as damage and then inpainted away.
    """
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    if count <= 1:
        return mask

    distances = cv2.distanceTransform(mask, cv2.DIST_L2, 5)
    thickness_map = np.zeros(count, dtype=np.float32)
    np.maximum.at(thickness_map, labels.ravel(), distances.ravel())

    cleaned = np.zeros_like(mask)
    min_area = max(18, int(mask.size * 1.0e-4))
    max_thickness = max(10.0, 0.02 * longest)

    for index in range(1, count):
        area = int(stats[index, cv2.CC_STAT_AREA])
        if area < min_area:
            continue
        length = float(max(stats[index, cv2.CC_STAT_WIDTH], stats[index, cv2.CC_STAT_HEIGHT]))
        thickness = float(thickness_map[index]) * 2.0
        if length < max(min_length, 0.01 * longest):
            continue
        if thickness > max_thickness:
            continue
        if length / max(thickness, 1.0) < min_elongation:
            continue
        cleaned[labels == index] = 255
    return cleaned


class HeuristicDetector:
    """Classical detector working on colours and local statistics."""

    name = "heuristic"

    def __init__(self, sensitivity: float = 0.5) -> None:
        # 0 = conservative, 1 = aggressive.
        self.sensitivity = float(min(1.0, max(0.0, sensitivity)))

    def _thin_structures(self, gray: np.ndarray) -> np.ndarray:
        """Scratches, cracks, creases and ink lines."""
        reference = cv2.medianBlur(gray, 15).astype(np.float32)
        residual = gray.astype(np.float32) - reference
        # An absolute floor matters: MAD collapses on soft photographs, and a
        # purely relative threshold then marks every eyelash and fabric edge.
        threshold = max(22.0 * (1.2 - 0.5 * self.sensitivity), 7.0 * _mad_sigma(residual))
        mask = np.zeros(gray.shape, dtype=np.uint8)
        mask[np.abs(residual) > threshold] = 255
        mask = _keep_large_components(mask, 1.0e-4)
        return _keep_thin_components(mask, max(gray.shape))

    def _flat_extremes(self, gray: np.ndarray) -> np.ndarray:
        """Torn, blown-out or crushed holes: flat, extreme and discontinuous."""
        values = gray.astype(np.float32)
        local_mean = cv2.blur(values, (9, 9))
        local_sq = cv2.blur(values**2, (9, 9))
        local_std = np.sqrt(np.maximum(local_sq - local_mean**2, 0.0))

        bright_cut = 238.0 - 12.0 * self.sensitivity
        dark_cut = 10.0 + 10.0 * self.sensitivity
        mask = np.zeros(gray.shape, dtype=np.uint8)
        mask[(local_std < 3.0) & ((gray >= bright_cut) | (gray <= dark_cut))] = 255

        # A plain sky is flat and bright too. Only keep flat regions that are
        # clearly different from the photo around them -- loss has an edge.
        min_area = max(24, int(mask.size * 5.0e-4))
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        inner_kernel = np.ones((7, 7), np.uint8)
        outer_kernel = np.ones((41, 41), np.uint8)
        cleaned = np.zeros_like(mask)
        for index in range(1, count):
            if int(stats[index, cv2.CC_STAT_AREA]) < min_area:
                continue
            component = np.where(labels == index, 255, 0).astype(np.uint8)
            inner = cv2.dilate(component, inner_kernel) > 0
            outer = cv2.dilate(component, outer_kernel) > 0
            band = outer & ~inner
            if not band.any():
                continue
            inside = float(np.median(values[component > 0]))
            outside = float(np.median(values[band]))
            if abs(inside - outside) >= 25.0:
                cleaned[labels == index] = 255
        return cleaned

    def _flat_discolouration(self, image: np.ndarray, gray: np.ndarray) -> np.ndarray:
        """Stains, foxing and mould: flat areas far more colourful than the photo.

        Historical prints are usually near-monochrome/sepia, so a uniform patch
        with markedly higher saturation is discolouration. This catches the
        interior of uniform stains, which a residual test cannot see.
        """
        saturation = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)[..., 1].astype(np.float32)
        values = gray.astype(np.float32)
        local_mean = cv2.blur(values, (9, 9))
        local_sq = cv2.blur(values**2, (9, 9))
        local_std = np.sqrt(np.maximum(local_sq - local_mean**2, 0.0))

        threshold = np.median(saturation) + (4.0 - 1.5 * self.sensitivity) * _mad_sigma(saturation)
        mask = np.zeros(gray.shape, dtype=np.uint8)
        mask[(saturation > threshold) & (local_std < 6.0)] = 255
        return _keep_large_components(mask, 1.0e-3)

    def _stains(self, image: np.ndarray, gray: np.ndarray) -> np.ndarray:
        """Low-frequency discolouration: colour shift without real detail."""
        pixels = image.astype(np.float32)
        sigma = max(8.0, 0.03 * max(gray.shape))
        reference = cv2.GaussianBlur(pixels, (0, 0), sigmaX=sigma, sigmaY=sigma)
        delta = np.linalg.norm(pixels - reference, axis=2)

        grad_x = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
        grad_y = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
        gradient = cv2.magnitude(grad_x, grad_y)

        threshold = np.median(delta) + (6.5 - 2.0 * self.sensitivity) * _mad_sigma(delta)
        mask = np.zeros(gray.shape, dtype=np.uint8)
        mask[(delta > threshold) & (gradient < 30)] = 255
        return _keep_large_components(mask, 6.0e-4)

    def detect(self, image: np.ndarray) -> DetectionResult:
        gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        smooth = cv2.GaussianBlur(gray, (3, 3), 0)

        mask = np.maximum.reduce(
            [
                self._thin_structures(smooth),
                self._flat_extremes(smooth),
                self._stains(image, smooth),
                self._flat_discolouration(image, smooth),
            ]
        )
        mask = _keep_large_components(mask, 1.5e-4, dilate=3)

        ratio = float((mask > 0).mean())
        if ratio > 0.6:
            logger.warning("Heuristic detector marked %.0f%% of the image", ratio * 100)
        return DetectionResult(mask=mask, backend=self.name, damage_ratio=ratio)


class UnetDetector:
    """Runs a trained U-Net checkpoint."""

    name = "unet"
    input_size = 512

    def __init__(self, model, device) -> None:
        self._model = model
        self._device = device

    def detect(self, image: np.ndarray) -> DetectionResult:
        import torch

        height, width = image.shape[:2]
        scale = self.input_size / max(height, width)
        resized = cv2.resize(image, (max(32, round(width * scale)), max(32, round(height * scale))))
        tensor = (
            torch.from_numpy(resized.astype(np.float32) / 255.0)
            .permute(2, 0, 1)
            .unsqueeze(0)
            .to(self._device)
        )
        with torch.inference_mode():
            logits = self._model(tensor)
            probability = torch.sigmoid(logits)[0, 0].float().cpu().numpy()
        probability = cv2.resize(probability, (width, height), interpolation=cv2.INTER_LINEAR)
        mask = np.where(probability > 0.5, 255, 0).astype(np.uint8)
        mask = _keep_large_components(mask, 1.5e-4, dilate=3)
        return DetectionResult(mask=mask, backend=self.name, damage_ratio=float((mask > 0).mean()))


def build_detector(backend: str | None, sensitivity: float = 0.5):
    """Return a detector according to the configured backend.

    ``auto`` prefers a trained U-Net when its checkpoint can be loaded and falls
    back to the heuristic detector otherwise. An explicit ``unet`` request
    raises when the checkpoint is missing, so misconfiguration is visible.
    """
    from app.config import settings
    from app.models.detector import get_unet_detector

    choice = (backend or settings.detection_backend or "auto").lower()
    if choice in ("auto", "unet"):
        try:
            detector = get_unet_detector()
            if detector is not None:
                return detector
        except Exception as exc:
            if choice == "unet":
                raise RuntimeError(f"U-Net detector unavailable: {exc}") from exc
            logger.info("U-Net detector unavailable (%s); using heuristic detector", exc)
    return HeuristicDetector(sensitivity)
