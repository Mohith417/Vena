"""Vena API: FastAPI application factory, CORS and router wiring."""

from __future__ import annotations

import logging
import threading
from contextlib import asynccontextmanager

import numpy as np
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import restore
from app.config import settings

logger = logging.getLogger(__name__)


def _warm_up() -> None:
    """Load models and run a tiny inference so the first user request is fast."""
    try:
        from app.services.detection import build_detector
        from app.services.inpainting import build_inpainter

        image = np.full((128, 128, 3), 128, dtype=np.uint8)
        mask = np.zeros((128, 128), dtype=np.uint8)
        mask[48:80, 48:80] = 255
        inpainter = build_inpainter(None)
        inpainter.inpaint(image, mask)
        build_detector(None, 0.5).detect(image)
        logger.info("Model warm-up complete (inpainting: %s)", inpainter.name)
    except Exception:
        logger.exception("Model warm-up failed; the first request will load models")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.preload_models:
        threading.Thread(target=_warm_up, daemon=True).start()
    yield


app = FastAPI(
    title="Vena API",
    version=__version__,
    description="Restoration of damaged historical images with damage detection, "
    "inpainting, quality scoring and per-pixel confidence.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Damage-Ratio", "X-Detector"],
)

app.include_router(restore.router)


@app.get("/")
def root() -> dict[str, str]:
    """Small landing payload so the host shows something useful."""
    return {"name": "Vena API", "version": __version__, "docs": "/docs", "health": "/health"}


@app.get("/health")
def health() -> dict:
    """Fast liveness probe; the frontend uses it to detect cold starts."""
    from app.services.inpainting import torch_device

    device = torch_device()
    return {
        "status": "ok",
        "cuda": device == "cuda",
        "device": device,
        "version": __version__,
        "inpaint_backend": settings.inpaint_backend,
        "detection_backend": settings.detection_backend,
    }
