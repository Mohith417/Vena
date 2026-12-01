# Deployment

Everything here uses free tiers. The backend is one Docker image (CPU-only);
the frontend is a static site.

## 1. Backend on Hugging Face Spaces

Free Spaces are CPU-only, which the code already expects: the device is chosen
at runtime and the OpenCV inpainting backend is always available.

1. Create a Space: <https://huggingface.co/new-space>
   - SDK: **Docker**
   - Hardware: **CPU basic (free)**
   - Visibility: public (or private; the API is reachable either way)
2. Copy `deploy/huggingface/README.md` into the Space root as `README.md`.
   Its front-matter sets `app_port: 7860`.
3. Push the contents of `backend/` to the Space repository
   (the Dockerfile is the build entrypoint):

```bash
# from the repository root, with the Space cloned next to Vena/
rsync -av --exclude '.venv' --exclude '__pycache__' --exclude 'tests' \
  backend/ ../vena-space/
cd ../vena-space
git add . && git commit -m "deploy: Vena API" && git push
```

4. In the Space settings, add these variables:

| Name | Value |
| --- | --- |
| `CORS_ORIGINS` | `https://your-frontend.vercel.app` (comma-separated, no trailing slash) |
| `PRELOAD_MODELS` | `true` (optional: warms LaMa at startup) |
| `MAX_SIDE` | `1024` |
| `MAX_UPLOAD_MB` | `10` |

Secrets are not needed — the app has no third-party API keys.

5. Wait for the build, then check:

```bash
curl https://<user>-<space>.hf.space/health
```

The first request after a period of inactivity wakes the Space; the frontend
must show a "waking up the server" state (the existing `App.tsx` retries for
about a minute).

### Notes and limits

- The LaMa weights (~200 MB) download on first use into the container's cache.
  On a free Space this happens again after a rebuild or restart. Set
  `ALLOW_WEIGHT_DOWNLOAD=false` to skip the download and always use OpenCV
  (faster cold start, lower quality on big holes).
- Free Spaces have limited RAM. Keep `MAX_SIDE=1024`; larger inputs are resized
  before inference anyway.
- The 200 MB download needs outbound network access, which Spaces provides.

### Alternative: any Docker host

```bash
cd backend
docker build -t vena-api .
docker run --rm -p 8000:8000 -e PORT=8000 -e CORS_ORIGINS=http://localhost:5173 vena-api
```

The image binds `${PORT:-7860}` so it works unchanged on Spaces.

## 2. Frontend on Vercel (or Netlify / Cloudflare Pages)

```bash
cd frontend
npm install
npm run build        # outputs dist/
```

Vercel: import the repository, set **Root Directory** to `frontend`, framework
preset Vite, then add the environment variable:

```
VITE_API_URL=https://<user>-<space>.hf.space
```

Vite inlines `VITE_*` variables at build time, so changing it requires a
redeploy.

## 3. Wiring them together

1. Deploy the backend first and note its URL.
2. Set `VITE_API_URL` on the frontend to that URL and redeploy.
3. Set `CORS_ORIGINS` on the backend to the frontend's exact origin, including
   `https://` and no trailing slash. Vercel preview URLs change per deployment —
   either add each one, or use a custom domain.
4. Test in the browser: `/health` should switch from "waking up the server" to
   online, and an upload should progress through the stages.

If the browser blocks requests with a CORS error, the origin in `CORS_ORIGINS`
does not match exactly. Compare the `Origin` header in the browser's network
tab with the configured value.

## 4. Custom domain (optional)

- Vercel Hobby supports custom domains; add the domain in Project → Settings →
  Domains and point DNS as instructed.
- For a free subdomain, `is-a.dev` offers `yourname.is-a.dev` via a GitHub pull
  request.
- You can front the API with `api.yourdomain.com` using a CNAME to the Space
  host, but update `CORS_ORIGINS` and `VITE_API_URL` if you do.

## 5. Uploading a trained detector

Once `ml/training` produces `unet_damage.pt`:

```bash
huggingface-cli upload <user>/vena-damage-unet unet_damage.pt
```

Then set on the backend:

```
DETECTION_BACKEND=auto
DETECTION_REPO_ID=<user>/vena-damage-unet
DETECTION_WEIGHTS_FILE=unet_damage.pt
```

The API downloads it on first use and silently falls back to the classical
detector if it cannot be loaded.

## 6. Post-deploy checklist

- [ ] `GET /health` returns `200` and `{"status": "ok"}`
- [ ] `POST /api/restore` with a test JPEG returns `202` and a `job_id`
- [ ] Polling reaches `done` and `/images/restored` returns a PNG
- [ ] Uploading a `.txt` file returns `415`
- [ ] The frontend origin is allowed (no CORS error in the console)
- [ ] `DELETE /api/jobs/{id}` returns `204`
