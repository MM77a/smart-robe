# Smart-Robe

**Sustainable fashion recommendation and virtual try-on with multimodal learning and diffusion models.**

Smart-Robe is an AI stylist that works with the clothes you already own. Swipe through clothes to show it
your taste, photograph your garments, and every day it suggests complete outfits for the weather and your
plans, learns from what you wear, nudges forgotten pieces back into rotation, and lets you preview a look on
your own photo. Your style is not one label: it is a weighted mix of 16 styles plus 5 continuous dimensions
(the **Style DNA**), split into what you want and what you own.

> Course project by Mao Jingqi. This repository is a full, runnable implementation of the proposal
> "Sustainable Fashion Recommendation and Virtual Try-On Synthesis via Multimodal Learning and Diffusion Models".

![Welcome, taste deck, Style DNA, today's outfit, try-on and closet](docs/screens-v2.jpg)

Welcome · swipe to show your taste · Style DNA petals · today's outfit collage · try-on with a before/after
slider · closet (owned vs wanted, colour filter, wear counts).

---

## How the proposal maps to the code

| Proposal | Implementation | File |
|---|---|---|
| **Layer 1 · Understand style**: CLIP image + text understanding (InfoNCE) | CLIP ViT-B/32 embeds every garment; zero-shot prompts tag category, formality, warmth and style words. K-Means on garment pixels names the dominant colour (CIE-Lab). | `backend/smartrobe/ml/embedder.py`, `ml/tagging.py` |
| **Your photos**: SAM / instance segmentation isolates clothes | Segment Anything (`SMARTROBE_SEGMENTER=sam`) or GrabCut (CPU default), with a fast path for plain studio backgrounds | `ml/segment.py` |
| **Layer 2 · Know your taste**: style test → initial profile, K-Means user groups, sequential taste evolution, two-tower match, cosine score | The style test is embedded with the same text encoder, so the profile lives in garment space and is assigned to the nearest of 10 style archetypes. Likes / wears / dislikes build a behaviour vector with exponential time decay (half-life 21 days). Users and garments meet in one embedding space and are scored by cosine similarity. | `ml/taste.py` |
| **Constrained multimodal compatibility modelling** | Hard constraints (occasion formality, temperature, layering) → outfit templates (top+bottom+shoes, dress+shoes, + outer layer when cold) → unary scores (taste, learned taste, CLIP occasion match, warmth fit, colour preference, rotation bonus) + pairwise compatibility (colour harmony, visual coherence, formality consistency) → Maximal Marginal Relevance for three *different* looks. Each look comes with readable reasons. | `ml/recommender.py` |
| **Personal style analysis** (Style DNA) | Each image gets probabilities over 16 style labels (CLIP + a logistic probe trained on FashionStyle14 street photos and Amazon product photos) and 5 dimensions (line, volume, energy, colour tone, formality). A person's style is the weighted sum over all their images (source weight × recency half-life of 180 days), with facets (K-Means), a monthly trend and a wanted-vs-owned comparison. Liked images also steer the recommender. | `ml/style_dna.py`, `services.py` |
| **Sustainability**: every item used more, better, longer | Rotation bonus for pieces not worn recently; closet header with 30-day utilisation, outfits possible without buying anything, cost per wear; "wanted vs owned" shows how to recreate a saved look from the closet before buying | `ml/recommender.py`, `ml/style_dna.py`, `frontend/src/pages/Closet.tsx` |
| **Layer 3 · Show the result**: conditional diffusion try-on | `overlay`: Keypoint R-CNN finds shoulders, hips and ankles and places the garment cut-outs (CPU, seconds). `diffusion_fast`: Stable Diffusion 1.5 inpainting with an LCM LoRA, 4 steps, keeps face and background from the original photo (about 18 s on a 4-core CPU). `diffusion`: 30-step inpainting for a GPU. `idm_vton`: hosted IDM-VTON Space. | `ml/tryon.py` |

Research behind the Style DNA (literature from fashion studies and computer vision, the taxonomy, public
datasets and experiment results) is in [docs/research/style-taxonomy.md](docs/research/style-taxonomy.md);
the experiment code is in [`research/`](#research-experiments). Real-time social-media trend crawling is not
included; yearly style trends are measured on Amazon purchase timestamps instead.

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
reasons and renders a try-on preview. It prints a link (`http://localhost:8000/?profile=<id>`) that opens
the profile in the app. The photos in `demo/` (and any you add there, or in `SMARTROBE_DECK_DIR`) are also
the cards a new user swipes through.

### Windows

Everything runs on Windows 10/11 without a graphics card. In PowerShell:

```powershell
# 1. Backend
cd backend
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1          # if blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-tryon.txt   # includes requirements-ml.txt; drop -tryon to skip diffusion
$env:SMARTROBE_TRYON = "diffusion_fast" # optional: realistic try-on by default
uvicorn smartrobe.main:app --port 8000

# 2. Web app (second PowerShell window)
cd frontend
npm install
npm run build                          # then open http://localhost:8000
```

On a laptop CPU the realistic try-on (`diffusion_fast`) takes roughly 30 to 60 seconds per image; the first
run downloads about 2 GB of weights. With an NVIDIA GPU install the CUDA build of PyTorch instead
(`--index-url https://download.pytorch.org/whl/cu124`); on an Apple-silicon Mac the default `pip install
torch torchvision` uses the Metal (MPS) backend. The device is picked automatically (CUDA, then MPS, then
CPU), so the code needs no change when you switch computers.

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
| `SMARTROBE_TRYON` | `overlay` | `overlay`, `diffusion_fast`, `diffusion`, `idm_vton` |
| `SMARTROBE_DECK_DIR` | `demo/` | images a new user swipes through |
| `SMARTROBE_DIFFUSION_MODEL` | `stabilityai/stable-diffusion-2-inpainting` | any diffusers inpainting model |
| `SMARTROBE_DATABASE_URL` | SQLite in `backend/var/` | any SQLAlchemy URL |
| `SMARTROBE_MEDIA_DIR` | `backend/var/media` | where photos and results are stored |

Generative try-on needs the extras: `pip install -r requirements-tryon.txt`. `diffusion_fast` is practical
on a CPU (seconds to a minute); the 30-step `diffusion` mode wants a GPU.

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
| `GET` | `/api/deck` · `POST /api/users/{id}/deck/{card}` | swipe cards; a like is stored as an inspiration |
| `GET` / `POST` | `/api/users/{id}/inspirations` | images that show taste: `liked`, `saved`, `purchased`, `worn` |
| `GET` | `/api/users/{id}/style-dna` | weighted style mix, dimensions, facets, trend; overall / wanted / owned and their comparison |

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
      style_dna.py    personal style analysis: 16 labels + 5 dimensions, weighting, wanted vs owned
      weights/        trained style probe (FashionStyle14 + Amazon product photos)
      tryon.py        Layer 3: pose-guided overlay, fast / full diffusion, IDM-VTON
  scripts/seed_demo.py
  tests/              pytest suite (runs offline with the simple embedder)
frontend/             React + Vite + Tailwind web app (pages: Taste, Dna, Today, TryOn, Closet)
research/             experiments behind the Style DNA (see below)
docs/research/        literature review, taxonomy and results
demo/                 sample garment photos and a person photo
```

## Research experiments

The style model was trained and evaluated with the scripts in `research/` (results as JSON in
`research/results/`, written up in [docs/research/style-taxonomy.md](docs/research/style-taxonomy.md)).
Datasets are downloaded by you and are not in the repository: FashionStyle14 (research use) and the
Clothing, Shoes & Jewelry part of Amazon Reviews 2023.

| Script | What it measures | Headline result |
|---|---|---|
| `train_style_probe.py` | one image → style, FashionStyle14 test split | 82.6% top-1 (paper ResNet50 72%, fashion-savvy people 82%) |
| `simulate_personas.py` | recovering a known style mix from n images | main style right 91% of the time from 20 images |
| `prepare_amazon.py`, `amazon_experiments.py` | 800 real Amazon shoppers: does the past predict the future? | style profile AUC 0.57 vs random 0.50; purchases are a weak style signal |
| `amazon_adapt.py` | training on street photos and product photos together | product photos 10% → 64% top-1, street photos still 80% |

```bash
python research/train_style_probe.py          # needs FashionStyle14 under /tmp/fs14
python research/prepare_amazon.py --out /tmp/amz --users 1500
python research/amazon_experiments.py --data /tmp/amz
python research/amazon_adapt.py --data /tmp/amz
python research/amazon_experiments.py --data /tmp/amz --no-tune --out exp3_4_amazon_adapted.json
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
  Use `diffusion_fast`, `diffusion` or `idm_vton` for photographic results. Inpainting re-draws a garment
  that matches the description; it does not copy every detail of your exact piece (IDM-VTON does).
- The style probe was trained on Japanese street snaps and Amazon titles used as weak labels; its labels are
  a starting point, not ground truth.
- Zero-shot tags are usually right for common garments but can confuse similar categories (for example a cami
  and a short dress). A garment's category can be corrected by tapping it in the closet.
