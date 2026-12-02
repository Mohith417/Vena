# Vena

Restore damaged historical images: detect the damage, reconstruct what is
missing, and show how much of the reconstruction can be trusted.

Vena is a full-stack application — React/Vite frontend and a Python/FastAPI +
PyTorch backend — built entirely with free tools and free hosting tiers.

```
upload -> detect damage mask -> inpaint missing regions -> quality score
       -> per-pixel confidence heatmap -> before/after view
```

## What makes it different

Most "photo restoration" demos just run an inpainting model on a hand-drawn
mask. Vena treats the problem as three separate, measurable steps:

| Requirement | How Vena does it |
| --- | --- |
| **Detect damaged regions** | Three classical detectors (thin residual, flat extremes, discolouration) with a robust MAD threshold, plus an optional trained U-Net |
| **Reconstruct missing portions** | Big-LaMa (Apache-2.0) inpainting, with an OpenCV fallback so the API always works |
| **Estimate quality and confidence** | No-reference quality breakdown (sharpness/contrast/noise/exposure) plus a TTA-based per-pixel confidence map |

The confidence map is the interesting part: it combines disagreement between
inpainting variants (test-time augmentation) with how deep each pixel sits
inside the damaged region, so the UI can warn "this fill is a guess" instead of
presenting every pixel as equally reliable.

## Repository layout

```
Vena/
├── backend/          # FastAPI app, ML inference, tests, Dockerfile
│   ├── app/
│   │   ├── api/          # HTTP routes (thin, no ML logic)
│   │   ├── models/       # Pydantic schemas, U-Net, checkpoint loader
│   │   ├── services/     # detection, inpainting, confidence, quality, jobs
│   │   └── utils/        # image helpers, rate limiter
│   └── tests/        # pytest suite (offline, no model downloads)
├── frontend/         # React + Vite + TypeScript + Tailwind
├── ml/               # Synthetic damage generator + U-Net training (Kaggle)
├── docs/             # Architecture, API and deployment notes
└── .clinerules/      # Rules that keep AI-assisted changes consistent
```

## Quick start (backend)

Requirements: Python 3.11, Node 18+ (frontend), Git.

```powershell
cd backend
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128  # or /cpu
pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

Open <http://127.0.0.1:8000/docs> for the interactive API. The first
restoration downloads the Big-LaMa weights (~200 MB) into the torch cache
unless `ALLOW_WEIGHT_DOWNLOAD=false`, in which case the OpenCV backend is used.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Set `VITE_API_URL` in `frontend/.env.local` to the backend origin
(`http://127.0.0.1:8000` locally, the Space URL in production).

The site is a dark single page with a generated Three.js chrome lens in the
hero (no external assets, paused off-screen, CSS fallback without WebGL2) and a
working restore studio: drag-and-drop upload, sensitivity control, job progress,
before/after slider, damage/confidence/heatmap views, quality report and image
download.

## API at a glance

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/health` | Liveness + device/backends (used for cold-start detection) |
| `POST` | `/api/detect` | Returns a damage mask PNG for preview/editing |
| `POST` | `/api/restore` | Upload image (+ optional mask) -> `202` with `job_id` |
| `GET` | `/api/jobs/{id}` | Poll status, progress and the full report |
| `GET` | `/api/jobs/{id}/images/{kind}` | `original`, `mask`, `overlay`, `restored`, `confidence`, `heatmap`, `difference` |
| `GET` | `/api/jobs/{id}/report` | Report JSON only |
| `DELETE` | `/api/jobs/{id}` | Discard a job and its images immediately |

Restoration is asynchronous: slow CPU inference never blocks a request.
Results live in memory for 15 minutes (`JOB_TTL_SECONDS`) and are never written
to disk.

Full details and curl examples: [docs/API.md](docs/API.md).

## Configuration

Everything is read from environment variables, so the same image runs locally
and deployed. See [backend/.env.example](backend/.env.example).

| Variable | Default | Meaning |
| --- | --- | --- |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated allowed browser origins |
| `MAX_UPLOAD_MB` | `10` | Upload size limit |
| `MAX_SIDE` | `1024` | Longest side kept for processing |
| `JOB_TTL_SECONDS` | `900` | How long results stay in memory |
| `INPAINT_BACKEND` | `auto` | `auto` / `lama` / `classical` |
| `DETECTION_BACKEND` | `auto` | `auto` / `unet` / `heuristic` |
| `ALLOW_WEIGHT_DOWNLOAD` | `true` | Let LaMa fetch weights on first use |
| `PRELOAD_MODELS` | `false` | Warm models at startup |
| `RATE_LIMIT_ENABLED` | `true` | Per-client rate limiting |
| `MAX_JOBS_PER_HOUR` | `40` | Restorations allowed per client per hour |
| `DETECTION_REPO_ID` | empty | Hugging Face repo with a trained U-Net checkpoint |

## Tests

```powershell
cd backend
python -m pytest tests -q
```

The suite runs fully offline: it forces the classical inpainter and heuristic
detector, so no weights are downloaded and no GPU is needed.

## Training the damage U-Net (optional)

`ml/` contains a synthetic damage generator and a training script that runs on a
free Kaggle GPU. See [ml/README.md](ml/README.md). Once a checkpoint exists,
point `DETECTION_REPO_ID` at it and the API prefers the U-Net over the classical
detector.

## Deployment

Backend: one Docker image that runs locally and on Hugging Face Spaces (CPU).
Frontend: any static host (Vercel, Netlify, Cloudflare Pages).

Step-by-step: [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## Roadmap

- [x] Async restore API with damage detection, LaMa inpainting, quality and confidence
- [x] Hand-painted mask support and a mask preview endpoint
- [x] Tests, Docker image, CI
- [x] Frontend: cinematic landing page and working studio (upload, progress, before/after slider, confidence views)
- [ ] Mask brush editing in the UI
- [ ] Train the U-Net on synthetic damage and publish the checkpoint
- [ ] Optional: face-aware enhancement and colorisation
- [ ] Optional: downloadable PDF restoration report

## Licence

MIT. Big-LaMa weights are Apache-2.0; see the model's upstream licence before
redistributing them.
