# API reference

Base URL: `http://127.0.0.1:8000` locally, your Space URL in production.
Interactive docs: `/docs` (Swagger) and `/redoc`.

All endpoints return JSON unless they return a PNG. Errors use FastAPI's
standard `{"detail": "..."}` shape.

## Health

```
GET /health
```

```json
{
  "status": "ok",
  "cuda": false,
  "device": "cpu",
  "version": "0.2.0",
  "inpaint_backend": "auto",
  "detection_backend": "auto"
}
```

Cheap and dependency-free: use it for cold-start detection ("waking up the
server"), not for readiness of the models.

## Preview a damage mask

```
POST /api/detect            multipart/form-data
  file=<image>
  sensitivity=0.5           optional, 0..1
```

Returns `image/png` (white = damaged) with headers:

| Header | Meaning |
| --- | --- |
| `X-Damage-Ratio` | share of damaged pixels, 0..1 |
| `X-Detector` | `heuristic` or `unet` |

Use this to show the mask before restoring, or to seed a mask-brush editor.

```bash
curl -X POST http://127.0.0.1:8000/api/detect \
  -F "file=@photo.jpg" -D -
```

## Start a restoration

```
POST /api/restore           multipart/form-data
  file=<image>              JPEG, PNG, WebP, BMP or TIFF, max 10 MB
  mask=<image>              optional hand-painted mask (white = restore)
  sensitivity=0.5           optional, only used when no mask is supplied
```

`202 Accepted`:

```json
{
  "job_id": "9f2c...",
  "image_width": 1024,
  "image_height": 768,
  "mask_source": "detected"
}
```

The image is resized so its longest side is at most `MAX_SIDE` (1024) before
processing; `image_width`/`image_height` are the processed size.

```bash
curl -X POST http://127.0.0.1:8000/api/restore -F "file=@photo.jpg"
curl -X POST http://127.0.0.1:8000/api/restore \
  -F "file=@photo.jpg" -F "mask=@mask.png"
```

## Poll a job

```
GET /api/jobs/{job_id}
```

While running:

```json
{
  "job_id": "9f2c...",
  "status": "running",
  "stage": "Reconstructing missing regions",
  "progress": 0.35,
  "error": null,
  "result": null
}
```

Stages: `Preparing image` → `Detecting damage` → `Reconstructing missing
regions` → `Estimating restoration confidence` → `Scoring image quality` →
`Done`.

When finished (`status: "done"`), `result` contains the report:

```json
{
  "damage_percent": 7.6,
  "damaged_pixels": 19923,
  "restored_pixels": 19923,
  "mean_confidence": 70.6,
  "low_confidence_percent": 28.1,
  "quality": {
    "quality_before": 83.8,
    "quality_after": 75.0,
    "sharpness_before": 71.2,
    "sharpness_after": 55.9,
    "contrast_before": 27.3,
    "contrast_after": 26.9,
    "noise_before": 88.4,
    "noise_after": 87.1
  },
  "inpaint_backend": "lama",
  "detection_backend": "heuristic",
  "device": "cuda",
  "elapsed_seconds": 6.02
}
```

`status: "error"` sets `error` to a message. Unknown or expired jobs return
`404`.

## Fetch result images

```
GET /api/jobs/{job_id}/images/{kind}
```

| `kind` | Content |
| --- | --- |
| `original` | Processed upload (EXIF-rotated, resized) |
| `mask` | Binary damage mask, white = damaged |
| `overlay` | Original with damage tinted red |
| `restored` | Restored image |
| `confidence` | Confidence map, white = certain, dark = uncertain |
| `heatmap` | Confidence colourised (red = uncertain, blue = certain) |
| `difference` | Amplified absolute difference |

All PNG, `Cache-Control: private, max-age=900`.

## Report only

```
GET /api/jobs/{job_id}/report
```

Returns the `result` object on its own. `409` while the job is still running.

## Delete a job

```
DELETE /api/jobs/{job_id}
```

`204 No Content`. The images are dropped from memory immediately.

## Status codes

| Code | Meaning |
| --- | --- |
| `202` | Restoration queued |
| `400` | Corrupt or empty image |
| `404` | Unknown/expired job or result kind |
| `409` | Report requested before the job finished |
| `413` | Upload exceeds `MAX_UPLOAD_MB` |
| `415` | Unsupported content type |
| `429` | Rate limit hit; `Retry-After` header is set |
