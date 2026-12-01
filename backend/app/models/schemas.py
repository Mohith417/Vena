from typing import Literal

from pydantic import BaseModel, Field

JobState = Literal["queued", "running", "done", "error"]


class JobCreated(BaseModel):
    """Returned immediately after an upload is accepted."""

    job_id: str
    image_width: int
    image_height: int
    mask_source: Literal["provided", "detected"]


class QualityScores(BaseModel):
    """No-reference quality estimates, all on a 0-100 scale."""

    quality_before: float
    quality_after: float
    sharpness_before: float
    sharpness_after: float
    contrast_before: float
    contrast_after: float
    noise_before: float
    noise_after: float


class JobResult(BaseModel):
    """Full restoration report attached to a finished job."""

    damage_percent: float = Field(description="Share of pixels marked as damaged")
    damaged_pixels: int
    restored_pixels: int
    mean_confidence: float = Field(description="0-100, mean confidence in restored pixels")
    low_confidence_percent: float = Field(description="0-100, share of pixels below 55%")
    quality: QualityScores
    inpaint_backend: str
    detection_backend: str
    device: str
    elapsed_seconds: float


class JobStatus(BaseModel):
    job_id: str
    status: JobState
    stage: str
    progress: float = Field(ge=0.0, le=1.0)
    error: str | None = None
    result: JobResult | None = None


class HealthResponse(BaseModel):
    status: str
    cuda: bool
    device: str
    version: str
    inpaint_backend: str
    detection_backend: str
