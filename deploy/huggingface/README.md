---
title: Vena API
emoji: 🖼️
colorFrom: yellow
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# Vena API

Restoration of damaged historical images: damage detection, LaMa inpainting,
no-reference quality scoring and a per-pixel confidence map.

This Space serves the FastAPI backend. Copy this file to the Space repository
root as `README.md` and push the contents of `backend/` next to it.

- Interactive docs: `/docs`
- Health: `/health`
- Restore: `POST /api/restore` (multipart `file`), then poll `GET /api/jobs/{id}`

Set `CORS_ORIGINS` to the deployed frontend origin.
