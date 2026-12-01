# Architecture

## Request flow

```
Browser ──POST /api/restore (multipart)──> FastAPI (validation, size limits)
                                              │
                                              ▼
                                        Job manager (thread pool, TTL)
                                              │
                            ┌─────────────────┴──────────────────┐
                            ▼                                    ▼
                    detect_damage()                     (later stages)
                            │
   ┌────────────────────────┼─────────────────────────┐
   ▼                        ▼                         ▼
thin residual        flat extremes            discolouration
(scratches)          (tears/holes)            (stains)
   └────────────────────────┼─────────────────────────┘
                            ▼
                   mask close + dilate (margin)
                            ▼
                  LaMa inpainting (2 variants)
                            ▼
          confidence map  +  quality before/after
                            ▼
        PNG results + JSON report stored in memory for 15 min
                            ▼
Browser polls GET /api/jobs/{id} until status == "done"
```

## Why each decision was made

### Asynchronous jobs instead of a blocking request

CPU inference for a 1024 px image takes seconds and free hosts enforce request
timeouts. `POST /api/restore` returns `202` with a job id immediately; the
browser polls progress. One worker thread is the default (`JOB_WORKERS=1`) so a
single small container cannot be overwhelmed.

### Two inpainting backends

Big-LaMa is the quality reference for large missing regions but needs a 200 MB
download. `INPAINT_BACKEND=auto` tries LaMa and falls back to OpenCV's Telea
inpainting if the weights or the network are unavailable. This keeps a fresh
clone usable and makes the Docker image robust on restricted networks.

### The mask margin is not cosmetic

Inpainting models synthesise from the pixels *just outside* the mask. During
development a torn region whose fringe stayed unmasked produced a bright fill:
the model treated the remaining white fringe as valid context and propagated it
inward. Closing pinholes and dilating the mask (`prepare_mask`) removed the
artefact and improved masked-region RMSE from ~107 to ~11 on a test image.
The margin scales with image size: `max(9 px, 1.5% of the longest side)`.

### Detection thresholds use MAD, not standard deviation

A plain `mean + k·std` threshold on a top-hat response marks several percent of
*any* textured photo as damage, because image statistics are dominated by real
texture and noise. Robust dispersion (median absolute deviation) plus component
area filtering keeps false positives near zero on clean images while still
finding 100% of synthetic scratches and holes in the test fixtures.

Three signals are needed because each one is blind to something:

| Signal | Finds | Blind to |
| --- | --- | --- |
| Residual vs large median | thin bright/dark strokes | uniform holes and stains (residual ≈ 0 inside) |
| Flat extremes | torn white/black holes | mid-tone stains |
| Saturation anomaly + flatness | uniform discolouration | stains in an already colourful photo |

### Confidence = variant disagreement + depth inside the mask

```
depth       = distance from the pixel to the nearest undamaged pixel
reach       = max(8 px, 6% of the longest side)
uncertainty = 0.65 · min(depth/reach, 1) + 0.35 · min(std(variants)/24, 1)
confidence  = 255 · (1 − uncertainty)      inside the mask, 255 outside
```

Two independent failure modes are covered: a pixel deep inside a large hole is
structurally unconstrained even if the model is stable, and a pixel where the
model disagrees with its mirrored run is unreliable even if it is close to
known content.

### Quality is no-reference and explainable

Historical photos have no clean ground truth, so quality is a composite of four
measurable properties: Laplacian variance (sharpness), luminance spread
(contrast), median residual in flat regions (noise), and clipped-pixel share
(exposure). Each sub-score is returned, not just the total, so a report can
explain *why* an image scores low.

Note: the total can move either way after restoration. A torn white hole is a
strong edge, which raises the sharpness component; removing it can lower the
global score even though the image is better. The damage percentage and the
confidence map are the honest indicators of restoration success.

### Privacy and resource limits

- Uploads are processed in memory and never persisted; results expire after
  `JOB_TTL_SECONDS` and `DELETE /api/jobs/{id}` drops them immediately.
- Uploads are capped by size (`MAX_UPLOAD_MB`) and decoded with a Pillow
  decompression-bomb limit.
- A sliding-window limiter (`MAX_JOBS_PER_HOUR` per client) protects the free
  CPU host.

## Production constraints

| Constraint | Consequence in the code |
| --- | --- |
| No GPU in production | Device chosen at runtime; classical backend always available |
| Cold starts on free hosting | `/health` is cheap; the frontend shows a "waking up" state; optional `PRELOAD_MODELS` |
| Ephemeral filesystem | Nothing is written to disk except the torch/HF model cache |
| Public URL | CORS from `CORS_ORIGINS`, rate limiting, upload validation |
