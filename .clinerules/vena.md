# Vena: project rules

Vena is a full-stack web app that restores damaged historical images:
upload -> detect damage mask -> inpaint -> quality score (before/after) -> confidence heatmap -> before/after view.

## Stack (do not swap without asking)
- Frontend: React + Vite + TypeScript + Tailwind (in /frontend)
- Backend: Python 3.11 + FastAPI (in /backend). Never use Python 3.13.
- ML: PyTorch. Damage detection = U-Net. Inpainting = LaMa (pretrained). Quality = pyiqa (BRISQUE/NIQE). Confidence = test-time augmentation variance.
- Training code lives in /ml and runs on Kaggle/Colab, never inside the backend.
- Everything must be free: no paid APIs, no paid services.

## Environment
- OS is Windows with PowerShell 5.1. Give PowerShell commands, not bash (no `touch`, `mkdir -p`, `&&`).
- Backend venv: `backend/.venv`. Run with `python -m uvicorn app.main:app --reload` from /backend.
- Local dev has an NVIDIA RTX 3050 (4 GB VRAM). Production is CPU-only.

## Deployment rules (the site must work deployed, not only on localhost)
1. Inference must run acceptably on CPU. Use `torch.cuda.is_available()` to choose the device; never assume CUDA.
2. Never hardcode `localhost` or ports in source. Frontend reads `VITE_API_URL`; backend reads `CORS_ORIGINS` and other settings from env vars (pydantic-settings).
3. Model weights are never committed to git. They are downloaded from Hugging Face Hub on first start into a cache folder.
4. Backend ships as one Dockerfile that runs locally and on Hugging Face Spaces (port 7860 on Spaces).
5. Restoration is an async job: POST creates a job and returns a job_id; the client polls GET /jobs/{id} for status and progress. Never block a request on slow inference.
6. Cap uploads (max 10 MB, resize longest side to 1024 px for processing) and validate file type.
7. Keep a fast /health endpoint. The frontend must handle cold starts with a "waking up the server" state.
8. Use temporary storage only; delete uploaded images and results after a short TTL. Do not store user images permanently.

## Backend structure
- backend/app/main.py: app creation, CORS, router registration only
- backend/app/api/: route handlers (thin, no ML logic)
- backend/app/services/: detection, inpainting, quality, confidence, job management
- backend/app/models/: Pydantic schemas and model loading
- backend/app/utils/: image helpers
- backend/app/config.py: settings from env
- backend/tests/: pytest tests for every service and endpoint

## Coding standards
- Python: type hints everywhere, small functions, docstrings on public functions, format with ruff.
- TypeScript: strict mode, no `any`, functional components, one component per file.
- Small focused commits using conventional commits (feat:, fix:, chore:, docs:).
- Add dependencies to requirements.txt / package.json when you use them. Keep PyTorch out of requirements.txt (installed separately per environment).
- Never commit secrets, .env files, model weights, datasets, or the venv. Provide `.env.example` instead.
- After changing code, run the relevant tests and tell me how to verify manually.
- Work in small steps. Explain what you changed in plain language and do not refactor unrelated files.

## Implementation status (keep this section current)
The backend is implemented and tested; the frontend is owned by the user.
- `app/api/restore.py` - restore/detect/job endpoints
- `app/services/` - detection, inpainting, confidence, quality, jobs, pipeline
- `app/models/` - schemas, U-Net architecture, checkpoint loader
- `app/utils/` - image helpers, rate limiter
- `backend/tests/` - offline pytest suite
- `backend/Dockerfile`, `docs/`, `ml/training/` - deployment, docs, training

The frontend is the user's: do not scaffold or restyle pages unless asked. It
must read `VITE_API_URL`, poll jobs and handle cold starts.

## Hard-won implementation rules
1. Always close and dilate the damage mask before inpainting
   (`utils.images.prepare_mask`, margin `max(9, 1.5% of the longest side)`).
   Without the margin the inpainting model treats leftover damage fringe as
   valid context and propagates it into the fill.
2. Detection thresholds use MAD (median absolute deviation), never mean+std:
   a std threshold marks several percent of any textured photo as damage.
3. Uniform damage (holes, stains) is invisible to residual filters; keep the
   flat-extreme and saturation channels alongside the thin-structure one.
4. Confidence = distance transform on the damaged mask (distance to the nearest
   known pixel) plus disagreement between inpainting variants. Do not invert it.
5. Quality is no-reference and can move either way after restoration; never
   claim an improvement that was not measured.
6. Tests must stay offline: force `INPAINT_BACKEND=classical`,
   `DETECTION_BACKEND=heuristic`, `ALLOW_WEIGHT_DOWNLOAD=false`.
