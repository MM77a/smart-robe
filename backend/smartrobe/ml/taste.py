"""Layer 2 – Know YOUR taste.

1. Style test → initial profile (cold start). The chosen style words and the user's own
   description are embedded with the same text encoder that tags garments, so the profile lives
   in the garment space. The profile is assigned to the nearest style archetype (the assignment
   step of K-Means over archetype centroids) to give the user a readable label.
2. Behaviour → taste evolution. Every like, wear, dislike or skip moves a behaviour vector
   towards or away from the garments involved. Older events decay exponentially, so the profile
   follows changes in taste over time instead of being dominated by old history.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

import numpy as np

from .embedder import Embedder, l2norm

QUIZ = {
    "styles": {
        "question": "Which styles feel most like you? (pick up to 3)",
        "options": {
            "minimalist": "Clean lines, neutral colours, nothing extra",
            "streetwear": "Oversized fits, sneakers, graphic pieces",
            "vintage": "Retro cuts and thrifted finds",
            "elegant": "Refined, tailored, polished",
            "sporty": "Athletic, comfortable, on the move",
            "bohemian": "Flowing fabrics, earthy tones, prints",
            "preppy": "Collars, knits, classic smart-casual",
            "edgy": "Leather, black, bold silhouettes",
            "romantic": "Soft colours, lace, florals",
            "business": "Sharp office wear and suiting",
        },
        "max": 3,
    },
    "colors": {"question": "Which colours do you love wearing?", "max": 5},
    "occasions": {
        "question": "What do you dress for most days?",
        "options": {"casual": "Everyday / campus", "work": "Office", "formal": "Events", "date": "Going out", "sport": "Sport"},
        "max": 3,
    },
    "description": {"question": "Describe your ideal outfit in a few words (optional)"},
}

ARCHETYPES = {
    "Quiet Minimalist": "a minimalist outfit with clean lines and neutral colours",
    "Street Creative": "an oversized streetwear outfit with sneakers and a hoodie",
    "Vintage Collector": "a vintage retro outfit with thrifted pieces",
    "Polished Classic": "an elegant tailored outfit for a refined look",
    "Active Mover": "a sporty athletic outfit for comfort and movement",
    "Free Spirit": "a bohemian outfit with flowing fabrics and earthy prints",
    "Smart Preppy": "a preppy smart casual outfit with a collared shirt and knitwear",
    "Bold Rebel": "an edgy all-black outfit with leather and bold silhouettes",
    "Soft Romantic": "a romantic outfit with soft pastel colours and florals",
    "Office Pro": "a sharp business outfit with a blazer and trousers",
}

EVENT_WEIGHTS = {"wear": 1.5, "like": 1.0, "skip": -0.3, "dislike": -1.0}
HALF_LIFE_DAYS = 21.0


def quiz_vector(answers: dict, embedder: Embedder) -> np.ndarray:
    texts = [f"a {s} outfit" for s in answers.get("styles", [])]
    desc = (answers.get("description") or "").strip()
    if desc:
        texts.append(desc[:200])
    if not texts:
        texts = ["a casual everyday outfit"]
    return l2norm(embedder.embed_texts(texts).mean(axis=0))


def nearest_archetype(vec: np.ndarray, embedder: Embedder) -> str:
    names = list(ARCHETYPES)
    centroids = embedder.embed_texts(list(ARCHETYPES.values()))
    return names[int(np.argmax(centroids @ vec))]


@dataclass
class TasteEvent:
    kind: str
    item_vectors: np.ndarray  # (n, d)
    at: datetime


def behaviour_vector(events: list[TasteEvent], dim: int, now: datetime | None = None) -> np.ndarray | None:
    """Recency-weighted sum of signed garment vectors. ``None`` until the user has interacted."""
    now = now or datetime.now(timezone.utc)
    acc = np.zeros(dim, dtype=np.float32)
    total = 0.0
    for e in events:
        if len(e.item_vectors) == 0 or e.kind not in EVENT_WEIGHTS:
            continue
        at = e.at if e.at.tzinfo else e.at.replace(tzinfo=timezone.utc)
        age = max((now - at).total_seconds() / 86400, 0.0)
        w = EVENT_WEIGHTS[e.kind] * math.pow(0.5, age / HALF_LIFE_DAYS)
        acc += w * l2norm(e.item_vectors.mean(axis=0))
        total += abs(w)
    if total < 1e-6 or np.linalg.norm(acc) < 1e-6:
        return None
    return l2norm(acc)
