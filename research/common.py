"""Shared helpers for the research scripts (run from the repository root)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
RESULTS = ROOT / "research" / "results"
RESULTS.mkdir(parents=True, exist_ok=True)


def embed_paths(paths: list[Path], cache: Path, batch: int = 64) -> np.ndarray:
    """CLIP image embeddings for a list of files, cached as .npz next to the run."""
    from smartrobe.ml.embedder import ClipEmbedder

    keys = [str(p) for p in paths]
    if cache.exists():
        data = np.load(cache, allow_pickle=False)
        if list(data["keys"]) == keys:
            return data["vecs"]
    emb = ClipEmbedder("openai/clip-vit-base-patch32")
    out = []
    for i in range(0, len(paths), batch):
        ims = []
        for p in paths[i:i + batch]:
            try:
                im = Image.open(p).convert("RGB")
                im.thumbnail((336, 336))
            except Exception:
                im = Image.new("RGB", (224, 224), "white")
            ims.append(im)
        out.append(emb.embed_images(ims))
        if (i // batch) % 10 == 0:
            print(f"  embedded {i + len(ims):,}/{len(paths):,}", flush=True)
    vecs = np.concatenate(out).astype(np.float32)
    cache.parent.mkdir(parents=True, exist_ok=True)
    np.savez(cache, keys=np.array(keys), vecs=vecs)
    return vecs
