from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings, read from environment variables / a .env file.

    Nothing here may hardcode a deployment host: values are supplied by the
    environment so the same image runs locally and on the host.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Comma separated list of allowed browser origins.
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Upload limits. Longest side is capped for CPU-friendly inference.
    max_upload_mb: int = 10
    max_side: int = 1024

    # How long job results are kept in memory before being discarded.
    job_ttl_seconds: int = 900

    # Number of worker threads running restoration pipelines.
    job_workers: int = 1

    # Inpainting backend: auto | lama | classical
    inpaint_backend: str = "auto"
    # Damage detection backend: auto | unet | heuristic
    detection_backend: str = "auto"

    # Optional Hugging Face repo ids for downloaded checkpoints. When unset the
    # services fall back to their dependency-free implementations.
    detection_repo_id: str = ""
    detection_weights_file: str = "unet_damage.pt"

    # Let the LaMa wrapper download its weights on first use.
    allow_weight_download: bool = True

    # Load models on startup instead of on the first request (also warms the
    # CPU caches, which matters on free hosting with cold starts).
    preload_models: bool = False

    # Per-client protection for the free CPU host.
    rate_limit_enabled: bool = True
    max_jobs_per_hour: int = 40

    # Directory for downloaded model weights (never inside the repo by default).
    model_cache_dir: str = ""


settings = Settings()
