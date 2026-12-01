"""Dataset of (clean photo, synthetic damage, mask) training triples."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from torch.utils.data import Dataset

from synthetic import damage_image

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp"}


def list_images(folder: str | Path) -> list[Path]:
    """Every readable image under ``folder`` (recursive)."""
    root = Path(folder)
    return sorted(
        path for path in root.rglob("*") if path.suffix.lower() in IMAGE_SUFFIXES
    )


class SyntheticDamageDataset(Dataset):
    """Loads clean images and applies fresh random damage on every epoch.

    Each item is a dict with ``image`` (3,H,W float32 in 0-1) and ``mask``
    (1,H,W float32 in 0-1).
    """

    def __init__(
        self,
        image_paths: list[Path],
        size: int = 512,
        length: int | None = None,
        severity: float = 0.5,
        seed: int = 0,
    ) -> None:
        if not image_paths:
            raise ValueError("No training images found")
        self.image_paths = image_paths
        self.size = size
        self.length = length or len(image_paths)
        self.severity = severity
        self.seed = seed
        self.epoch = 0

    def __len__(self) -> int:
        return self.length

    def set_epoch(self, epoch: int) -> None:
        """Change the RNG stream so damage differs between epochs."""
        self.epoch = epoch

    def _load(self, path: Path) -> np.ndarray | None:
        image = cv2.imread(str(path), cv2.IMREAD_COLOR)
        if image is None:
            return None
        image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        height, width = image.shape[:2]
        side = min(height, width)
        if side < self.size:
            image = cv2.resize(image, (self.size, self.size), interpolation=cv2.INTER_CUBIC)
        else:
            top = np.random.randint(0, height - self.size + 1)
            left = np.random.randint(0, width - self.size + 1)
            image = image[top : top + self.size, left : left + self.size]
        return image

    def __getitem__(self, index: int):
        import torch

        rng = np.random.default_rng(self.seed + index + self.epoch * 100_003)
        path = self.image_paths[index % len(self.image_paths)]
        image = self._load(path)
        while image is None:  # skip unreadable files
            index += 1
            path = self.image_paths[index % len(self.image_paths)]
            image = self._load(path)

        damaged, mask = damage_image(image, rng, self.severity)

        # Augment with flips; the damage is already applied, so flip both.
        if rng.random() < 0.5:
            damaged = np.fliplr(damaged)
            mask = np.fliplr(mask)
        if rng.random() < 0.5:
            damaged = np.flipud(damaged)
            mask = np.flipud(mask)

        image_tensor = torch.from_numpy(
            np.ascontiguousarray(damaged.astype(np.float32) / 255.0)
        ).permute(2, 0, 1)
        mask_tensor = torch.from_numpy(
            np.ascontiguousarray((mask > 0).astype(np.float32))
        ).unsqueeze(0)
        return {"image": image_tensor, "mask": mask_tensor}


def split_paths(paths: list[Path], val_fraction: float = 0.1) -> tuple[list[Path], list[Path]]:
    """Shuffle and split a file list into train/validation."""
    shuffled = paths.copy()
    np.random.default_rng(42).shuffle(shuffled)
    cut = max(1, int(len(shuffled) * (1 - val_fraction)))
    return shuffled[:cut], shuffled[cut:] or shuffled[:1]
