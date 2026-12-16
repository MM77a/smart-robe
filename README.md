# Smart-Robe

**Sustainable fashion recommendation and virtual try-on with multimodal learning and diffusion models.**

Smart-Robe is an AI stylist that works with the clothes you already own. Photograph your garments, take a
short style test, and every day it suggests complete outfits for the weather and your plans, learns from
what you wear, nudges forgotten pieces back into rotation, and lets you preview a look on your own photo.

> Course project by Mao Jingqi. This repository is a full, runnable implementation of the proposal
> "Sustainable Fashion Recommendation and Virtual Try-On Synthesis via Multimodal Learning and Diffusion Models".

| Today's outfits | Wardrobe | Impact |
|---|---|---|
| ![Today](docs/today.jpg) | ![Wardrobe](docs/wardrobe.jpg) | ![Impact](docs/impact.jpg) |
| Three different looks for the occasion and temperature, with reasons | Photos are cut out and tagged by AI | How much of the wardrobe is actually worn |

---

## How the proposal maps to the code

| Proposal | Implementation | File |
|---|---|---|
| **Layer 1 · Understand style**: CLIP image + text understanding (InfoNCE) | CLIP ViT-B/32 embeds every garment; zero-shot prompts tag category, formality, warmth and style words. K-Means on garment pixels names the dominant colour (CIE-Lab). | `backend/smartrobe/ml/embedder.py`, `ml/tagging.py` |
| **Your photos**: SAM / instance segmentation isolates clothes | Segment Anything (`SMARTROBE_SEGMENTER=sam`) or GrabCut (CPU default), with a fast path for plain studio backgrounds | `ml/segment.py` |
| **Layer 2 · Know your taste**: style test → initial profile, K-Means user groups, sequential taste evolution, two-tower match, cosine score | The style test is embedded with the same text encoder, so the profile lives in garment space and is assigned to the nearest of 10 style archetypes. Likes / wears / dislikes build a behaviour vector with exponential time decay (half-life 21 days). Users and garments meet in one embedding space and are scored by cosine similarity. | `ml/taste.py` |
| **Constrained multimodal compatibility modelling** | Hard constraints (occasion formality, temperature, layering) → outfit templates (top+bottom+shoes, dress+shoes, + outer layer when cold) → unary scores (taste, learned taste, CLIP occasion match, warmth fit, colour preference, rotation bonus) + pairwise compatibility (colour harmony, visual coherence, formality consistency) → Maximal Marginal Relevance for three *different* looks. Each look comes with readable reasons. | `ml/recommender.py` |
| **Sustainability**: every item used more, better, longer | Rotation bonus for pieces not worn recently; Impact page with 30-day utilisation, outfits possible without buying anything, cost per wear, never-worn pieces | `ml/recommender.py`, `services.py`, `frontend/src/pages/Insights.tsx` |
| **Layer 3 · Show the result**: conditional diffusion try-on | `overlay`: Keypoint R-CNN finds shoulders, hips and ankles and places the garment cut-outs (CPU, seconds). `diffusion`: Stable Diffusion inpainting re-draws the clothing region conditioned on the overlay and a text description from the tags. `idm_vton`: hosted IDM-VTON Space. | `ml/tryon.py` |

Real-time trend crawling and Fashion-Gen fine-tuning from the proposal are not included: the app uses
pretrained CLIP without fine-tuning.

---

## Quick start

### Option A: Docker (one command)

```bash
docker compose up --build
# open http://localhost:8000
```

Model weights (CLIP about 600 MB, pose model about 170 MB) download on first use into the `models` volume.

### Option B: run locally

Requirements: Python 3.11+, Node 20+.

```bash
# 1. Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu   # or the CUDA build
pip install -r requirements-ml.txt
uvicorn smartrobe.main:app --reload --port 8000

# 2. Web app (second terminal)
cd frontend
npm install
npm run dev            # http://localhost:5173, proxies /api to :8000
```

To serve everything from one port, run `npm run build` in `frontend/`; FastAPI then serves the built app
at http://localhost:8000.

### Demo data

```bash
cd backend
python -m scripts.seed_demo --tryon
```

This creates a profile from the photos in `demo/`, runs the style test, prints three outfits with their
reasons and renders a try-on preview. Paste the printed profile id into "Already have a profile?" in the app.

### Lightweight mode (no PyTorch)

`pip install -r requirements.txt` alone runs the whole app with a colour-histogram embedder and GrabCut.
Recommendations still work (constraints, colour harmony, rotation, learning from feedback), but
auto-tagging is off, so you pick each garment's category, and try-on uses silhouette proportions instead of
pose keypoints.

---

## Configuration

All settings are environment variables (or `backend/.env`, see `backend/.env.example`).

| Variable | Default | Options |
|---|---|---|
| `SMARTROBE_EMBEDDER` | `auto` | `clip`, `simple`, `auto` (CLIP when PyTorch is installed) |
| `SMARTROBE_SEGMENTER` | `auto` | `grabcut`, `sam`, `none` |
| `SMARTROBE_TRYON` | `overlay` | `overlay`, `diffusion`, `idm_vton` |
| `SMARTROBE_DIFFUSION_MODEL` | `stabilityai/stable-diffusion-2-inpainting` | any diffusers inpainting model |
| `SMARTROBE_DATABASE_URL` | SQLite in `backend/var/` | any SQLAlchemy URL |
| `SMARTROBE_MEDIA_DIR` | `backend/var/media` | where photos and results are stored |

Generative try-on needs the extras: `pip install -r requirements-tryon.txt`. Diffusion runs on CPU but
takes minutes per image; use a GPU for a live demo.

---

## API

Interactive docs at http://localhost:8000/docs. Main endpoints:

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/users` | create a profile |
| `PUT` | `/api/users/{id}/quiz` | style test → taste profile + archetype |
| `POST` | `/api/users/{id}/items` | upload a garment photo (segment, embed, tag) |
| `PATCH` / `DELETE` | `/api/items/{id}` | correct tags, set price / remove |
| `GET` | `/api/users/{id}/outfits?occasion=work&temp_c=12&rain=false` | ranked outfits with reasons |
| `POST` | `/api/users/{id}/events` | `like`, `dislike`, `wear`, `skip` feedback |
| `GET` | `/api/users/{id}/insights` | sustainability statistics |
| `POST` | `/api/users/{id}/tryon` → `GET /api/tryon/{job}` | asynchronous try-on job |

---

## Project layout

```
backend/
  smartrobe/
    api.py            HTTP routes
    services.py       glue between the database and the ML layers
    db.py             SQLAlchemy models (users, items, events, try-on jobs)
    ml/
      embedder.py     Layer 1: CLIP / simple embeddings
      segment.py      garment cut-outs (SAM, GrabCut)
      tagging.py      zero-shot tags, K-Means colour
      taste.py        Layer 2: style test, archetypes, behaviour learning
      recommender.py  constrained outfit generation, compatibility, MMR
      tryon.py        Layer 3: pose-guided overlay, diffusion, IDM-VTON
  scripts/seed_demo.py
  tests/              pytest suite (runs offline with the simple embedder)
frontend/             React + Vite + Tailwind web app
demo/                 sample garment photos and a person photo
```

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

## Limits worth knowing

- Profiles have no passwords: anyone with the profile id can open it. Fine for a demo, not for public hosting.
- The quick try-on preview pastes flat cut-outs onto the body; it shows colours and proportions, not draping.
  Use `diffusion` or `idm_vton` for photographic results.
- Zero-shot tags are usually right for common garments but can confuse similar categories (for example a cami
  and a short dress). Every tag can be corrected in the Wardrobe page.
