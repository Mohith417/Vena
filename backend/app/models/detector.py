"""Loading of an optional trained damage-detection checkpoint.

Weights are never committed to git. They are looked up in this order:

1. a local file (``DETECTION_WEIGHTS_FILE``),
2. a Hugging Face Hub repo (``DETECTION_REPO_ID`` + ``DETECTION_WEIGHTS_FILE``).

If neither is available the service returns ``None`` and the API falls back to
the classical detector, so a fresh clone still works.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from app.config import settings
from app.services.inpainting import torch_device

logger = logging.getLogger(__name__)


def _weights_path() -> Path | None:
    local = Path(settings.detection_weights_file)
    if local.is_file():
        return local

    if not settings.detection_repo_id:
        return None

    from huggingface_hub import hf_hub_download

    download_kwargs: dict[str, str] = {}
    if settings.model_cache_dir:
        download_kwargs["local_dir"] = settings.model_cache_dir
    path = hf_hub_download(
        repo_id=settings.detection_repo_id,
        filename=settings.detection_weights_file,
        **download_kwargs,
    )
    logger.info("Downloaded damage-detection weights to %s", path)
    return Path(path)


@lru_cache(maxsize=1)
def get_unet_detector():
    """Return a ready ``UnetDetector`` or ``None`` when no checkpoint exists."""
    from app.models.unet import UNet
    from app.services.detection import UnetDetector

    path = _weights_path()
    if path is None:
        return None

    import torch

    device = torch_device()
    model = UNet(base=32)
    state = torch.load(path, map_location=device)
    if isinstance(state, dict) and "model" in state:
        state = state["model"]
    model.load_state_dict(state)
    model.eval()
    model.to(device)
    logger.info("Loaded damage-detection checkpoint from %s on %s", path, device)
    return UnetDetector(model=model, device=device)
