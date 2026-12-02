# Vena frontend

The Vena landing page and restore studio: a dark, cinematic single page built
around a live Three.js hero (chrome lens + starfield, no external assets), a
manifesto, the capabilities list and a working restoration studio.

## Run

```powershell
npm install
Copy-Item .env.example .env.local
npm run dev
```

`.env.local` must contain the backend origin, for example:

```
VITE_API_URL=http://127.0.0.1:8000
```

The studio posts to `POST /api/restore`, polls `GET /api/jobs/{id}`, then shows
the before/after slider, damage mask, confidence map and heatmap. Result images
come from `GET /api/jobs/{id}/images/{kind}`.

## Scripts

| Command | Purpose |
| --- | --- |
| `npm run dev` | Vite dev server |
| `npm run build` | Type-check (`tsc -b`) and production build |
| `npm run preview` | Serve the built app |
| `npm run lint` | Oxlint |

## Structure

```
src/
├── App.tsx                 # page composition
├── lib/api.ts              # typed API client (health, jobs, images)
└── components/
    ├── HeroScene.tsx       # Three.js chrome lens + stars (disposed on unmount)
    ├── Hero.tsx            # hero copy and calls to action
    ├── Nav.tsx             # fixed nav + mobile menu
    ├── Manifesto.tsx       # manifesto and open-stack marquee
    ├── Capabilities.tsx    # numbered pipeline stages
    ├── Studio.tsx          # upload, polling, report, downloads
    ├── BeforeAfter.tsx     # pointer/keyboard comparison slider
    └── Footer.tsx
```

The Three.js scene pauses off-screen and honours `prefers-reduced-motion`; it
falls back to a CSS gradient when WebGL2 is unavailable.
