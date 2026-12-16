"""Personal style analysis ("Style DNA").

Given a person's images (clothes they own, bought, wore, liked or saved), work out what they like:

1. **Per-image style classification.** A linear probe on CLIP image embeddings, trained on
   FashionStyle14 (Takagi et al., ICCV Workshops 2017; 14 street-snap styles), gives a probability
   for each style. Without the trained probe the classifier falls back to CLIP zero-shot prompts.
   Training: ``python -m scripts.train_style_probe``.
2. **Weighted aggregation.** Each image is weighted by how strong a signal it is (a purchase or a
   worn outfit counts more than a saved picture) and by recency, then the style probabilities are
   averaged into a personal style distribution.
3. **Style facets.** K-Means over the image embeddings (k chosen by silhouette score) finds the
   different "sides" of someone's taste, e.g. clean office looks on weekdays and street wear on
   weekends; each facet is labelled by its dominant style and colours.
4. **Taste over time.** With dated images, the monthly share of each style shows what is rising or
   fading in the person's taste.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np

from .embedder import Embedder, get_embedder

WEIGHTS_PATH = Path(__file__).with_name("weights") / "style_probe.npz"

# Style labels. Fourteen follow FashionStyle14 (Takagi et al. 2017), which provides training images;
# Minimal and Sporty are common in Chinese and Western wardrobes but absent there, so they are scored
# zero-shot. Each entry: display name, Chinese name, one-line description, FashionStyle14 folder (or
# None), zero-shot prompts.
STYLES: dict[str, tuple[str, str, str, str | None, tuple[str, ...]]] = {
    "minimal": ("Minimal", "极简", "Clean lines, neutral colours, nothing extra", None,
                ("a minimalist outfit with clean lines and neutral colours", "a simple plain monochrome minimalist look")),
    "classic": ("Classic", "经典", "Modest, timeless pieces that work anywhere", "conservative",
                ("a classic conservative modest outfit", "a timeless traditional neat outfit")),
    "clean_casual": ("Clean casual", "通勤休闲", "Neat, put-together everyday wear", "kireime-casual",
                     ("a neat clean smart casual outfit", "a tidy polished everyday casual look")),
    "street": ("Street", "街头", "Urban, oversized, sneakers", "street",
               ("an urban streetwear outfit with sneakers", "an oversized hip hop street style look")),
    "sporty": ("Sporty", "运动", "Athletic, technical fabrics, on the move", None,
               ("a sporty athletic outfit", "athleisure sportswear with leggings and running shoes")),
    "natural": ("Natural", "自然", "Relaxed linen and cotton, earthy tones", "natural",
                ("a relaxed natural outfit in linen and earthy tones", "a loose comfortable cotton outfit")),
    "feminine": ("Feminine", "温柔", "Soft lines, skirts and graceful details", "feminine",
                 ("a soft feminine outfit with a skirt", "a graceful gentle ladylike outfit")),
    "sweet": ("Sweet", "甜美", "Cute, youthful and playful", "girlish",
              ("a cute girlish youthful outfit", "a sweet playful pastel outfit with bows")),
    "dreamy": ("Dreamy", "梦幻", "Pastels, layers, lace and tulle", "fairy",
               ("a dreamy fairy-like outfit with lace and tulle", "an ethereal pastel layered outfit")),
    "elegant": ("Elegant", "优雅", "Occasion-ready, polished and refined", "dressy",
                ("an elegant dressy outfit for a party", "a refined glamorous evening outfit")),
    "retro": ("Retro", "复古", "Vintage-inspired cuts and prints", "retro",
              ("a retro vintage outfit", "a 70s inspired vintage look")),
    "edgy": ("Edgy", "酷感", "Leather, black and rock energy", "rock",
             ("a rock style outfit with black leather", "an edgy punk outfit")),
    "glam": ("Glam", "张扬性感", "Bold, body-confident, eye-catching", "gal",
             ("a bold sexy glamorous outfit", "a flashy body-conscious party outfit")),
    "avant_garde": ("Avant-garde", "前卫", "Sculptural, monochrome, designer edge", "mode",
                    ("an avant-garde designer outfit with unusual shapes", "a monochrome high fashion mode look")),
    "ethnic": ("Ethnic", "民族", "Global prints, folk textures and crafts", "ethnic",
               ("an ethnic folk outfit with traditional prints", "a bohemian outfit with tribal patterns")),
    "lolita": ("Lolita", "洛丽塔", "Doll-like, Victorian-inspired silhouettes", "lolita",
               ("a lolita fashion dress with frills", "a victorian doll-like outfit with petticoat")),
}
STYLE_KEYS = list(STYLES)
FS14_TO_STYLE = {v[3]: k for k, v in STYLES.items() if v[3]}

# Continuous style dimensions, -1 .. +1, measured as CLIP similarity to the two poles ("semantic axes").
DIMENSIONS: dict[str, tuple[str, str, str, tuple[str, ...], tuple[str, ...]]] = {
    "line": ("Line", "曲直", "curved ↔ straight",
             ("clothing with soft curved flowing lines", "a rounded soft draped silhouette"),
             ("clothing with straight sharp structured lines", "a tailored angular silhouette")),
    "volume": ("Volume", "量感", "delicate ↔ bold",
               ("delicate dainty small-scale clothing details", "a light fine minimal silhouette"),
               ("bold oversized large-scale clothing", "chunky voluminous statement clothing")),
    "energy": ("Energy", "动静", "calm ↔ dynamic",
               ("a calm quiet understated outfit", "a restrained serene outfit"),
               ("a dynamic striking outfit with high energy", "a lively attention-grabbing outfit")),
    "color_tone": ("Colour tone", "色彩软硬", "soft ↔ strong",
                   ("soft muted pastel low contrast colours", "gentle light desaturated colours"),
                   ("strong saturated high contrast colours", "bold vivid dark contrasting colours")),
    "formality": ("Formality", "正式度", "casual ↔ formal",
                  ("a very casual relaxed outfit", "loungewear and casual weekend clothes"),
                  ("a formal business or evening outfit", "a dressed-up formal look")),
}

SOURCE_WEIGHTS = {"purchased": 1.5, "worn": 1.5, "owned": 1.0, "liked": 1.0, "saved": 0.7}
RECENCY_HALF_LIFE_DAYS = 180.0


# ── classifier ───────────────────────────────────────────────────────────────

class StyleClassifier:
    """Per-image style probabilities (16 labels) and dimension coordinates (5 axes).

    * Zero-shot: CLIP similarity to an ensemble of prompts per style.
    * Probe (after ``research/train_style_probe.py``): a logistic-regression head on CLIP features,
      trained on FashionStyle14 for its 14 styles, blended with the zero-shot scores so Minimal and
      Sporty (no training data) keep a share: ``p = alpha * probe + (1 - alpha) * zero_shot``.
    * Dimensions: (similarity to the "+" pole) - (similarity to the "-" pole), standardised with
      statistics from a reference image set and squashed to -1..1.
    """

    def __init__(self, embedder: Embedder, weights_path: Path = WEIGHTS_PATH) -> None:
        self.embedder = embedder
        self.mode = "zero-shot"
        self.meta: dict = {}
        self.alpha = 0.0
        self.style_text = np.stack([
            _mean_text(embedder, STYLES[k][4]) for k in STYLE_KEYS
        ])
        self.dim_neg = np.stack([_mean_text(embedder, DIMENSIONS[d][3]) for d in DIMENSIONS])
        self.dim_pos = np.stack([_mean_text(embedder, DIMENSIONS[d][4]) for d in DIMENSIONS])
        self.dim_mean = np.zeros(len(DIMENSIONS), np.float32)
        self.dim_std = np.full(len(DIMENSIONS), 0.02, np.float32)
        if weights_path.exists():
            data = np.load(weights_path, allow_pickle=False)
            if int(data["dim"]) == embedder.dim and [str(c) for c in data["classes"]] == STYLE_KEYS:
                self.W, self.b = data["W"].astype(np.float32), data["b"].astype(np.float32)
                self.mean, self.scale = data["mean"].astype(np.float32), data["scale"].astype(np.float32)
                self.probe_cols = data["probe_cols"].astype(int)
                self.alpha = float(data["alpha"])
                self.dim_mean, self.dim_std = data["dim_mean"], data["dim_std"]
                self.mode = "probe"
                self.meta = {k: float(data[k]) for k in ("test_accuracy", "test_top3") if k in data}

    def zero_shot(self, vecs: np.ndarray) -> np.ndarray:
        return _softmax(100.0 * np.atleast_2d(vecs) @ self.style_text.T)

    def probe(self, vecs: np.ndarray) -> np.ndarray:
        """Probability over the FashionStyle14-backed labels, padded with zeros to 16."""
        z = ((np.atleast_2d(vecs) - self.mean) / self.scale) @ self.W.T + self.b
        out = np.zeros((len(z), len(STYLE_KEYS)), np.float32)
        out[:, self.probe_cols] = _softmax(z)
        return out

    def predict_proba(self, vecs: np.ndarray) -> np.ndarray:
        vecs = np.atleast_2d(vecs).astype(np.float32)
        zs = self.zero_shot(vecs)
        if self.mode != "probe":
            return zs
        p = self.alpha * self.probe(vecs) + (1 - self.alpha) * zs
        return p / p.sum(axis=1, keepdims=True)

    def raw_dimensions(self, vecs: np.ndarray) -> np.ndarray:
        v = np.atleast_2d(vecs).astype(np.float32)
        return v @ self.dim_pos.T - v @ self.dim_neg.T

    def dimensions(self, vecs: np.ndarray) -> np.ndarray:
        z = (self.raw_dimensions(vecs) - self.dim_mean) / self.dim_std
        return np.tanh(z / 2).astype(np.float32)


def _mean_text(embedder: Embedder, prompts: tuple[str, ...]) -> np.ndarray:
    v = embedder.embed_texts(list(prompts)).mean(axis=0)
    return v / max(np.linalg.norm(v), 1e-8)


def _softmax(z: np.ndarray) -> np.ndarray:
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return (e / e.sum(axis=1, keepdims=True)).astype(np.float32)


@lru_cache
def _classifier(embedder_name: str) -> StyleClassifier:
    return StyleClassifier(get_embedder())


def get_classifier() -> StyleClassifier:
    return _classifier(get_embedder().name)


# ── aggregation ──────────────────────────────────────────────────────────────

@dataclass
class Sample:
    id: str
    vec: np.ndarray
    probs: np.ndarray
    source: str = "owned"
    color: str | None = None
    category: str | None = None
    taken_at: datetime | None = None
    image_url: str | None = None
    dims: np.ndarray | None = None


def sample_weight(s: Sample, now: datetime) -> float:
    w = SOURCE_WEIGHTS.get(s.source, 1.0)
    if s.taken_at is not None:
        t = s.taken_at if s.taken_at.tzinfo else s.taken_at.replace(tzinfo=timezone.utc)
        age = max((now - t).total_seconds() / 86400, 0.0)
        w *= math.pow(0.5, age / RECENCY_HALF_LIFE_DAYS)
    return w


def style_distribution(samples: list[Sample], now: datetime | None = None) -> np.ndarray:
    now = now or datetime.now(timezone.utc)
    w = np.array([sample_weight(s, now) for s in samples], dtype=np.float64)
    P = np.stack([s.probs for s in samples]).astype(np.float64)
    dist = (w[:, None] * P).sum(axis=0) / max(w.sum(), 1e-9)
    return dist / dist.sum()


def _confidence(dist: np.ndarray, n: int) -> float:
    """0..1: how sure the profile is. Grows with the number of images and a peaked distribution."""
    entropy = -(dist * np.log(dist + 1e-12)).sum() / math.log(len(dist))
    return round(float((1 - math.exp(-n / 12)) * (1 - 0.6 * entropy)), 3)


def facets(samples: list[Sample], max_k: int = 4) -> list[dict]:
    """Cluster the images into the distinct sides of a person's style."""
    n = len(samples)
    if n < 6:
        return []
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score

    X = np.stack([s.vec for s in samples])
    best_k, best_labels, best_score = 1, np.zeros(n, int), 0.06  # need a real structure to split
    for k in range(2, min(max_k, n // 3) + 1):
        labels = KMeans(n_clusters=k, n_init=5, random_state=0).fit_predict(X)
        if np.bincount(labels).min() < max(2, n // 10):
            continue
        score = silhouette_score(X, labels, metric="cosine")
        if score > best_score:
            best_k, best_labels, best_score = k, labels, score
    out = []
    for c in range(best_k):
        members = [s for s, l in zip(samples, best_labels) if l == c]
        dist = np.mean([s.probs for s in members], axis=0)
        top = int(dist.argmax())
        centroid = np.mean([s.vec for s in members], axis=0)
        closest = sorted(members, key=lambda s: -float(s.vec @ centroid))[:4]
        colors = Counter(s.color for s in members if s.color and s.color != "unknown").most_common(3)
        out.append({
            "style": STYLE_KEYS[top], "label": STYLES[STYLE_KEYS[top]][0], "label_zh": STYLES[STYLE_KEYS[top]][1],
            "share": round(len(members) / n, 3),
            "colors": [c for c, _ in colors],
            "examples": [s.image_url for s in closest if s.image_url],
        })
    return sorted(out, key=lambda f: -f["share"])


def trend(samples: list[Sample]) -> list[dict]:
    """Monthly style shares and the styles gaining or losing ground (needs 2+ months of dates)."""
    by_month: dict[str, list[np.ndarray]] = defaultdict(list)
    for s in samples:
        if s.taken_at:
            by_month[s.taken_at.strftime("%Y-%m")].append(s.probs)
    months = sorted(by_month)
    if len(months) < 2:
        return []
    shares = np.stack([np.mean(by_month[m], axis=0) for m in months])  # (months, styles)
    x = np.arange(len(months), dtype=np.float64)
    out = []
    for j, key in enumerate(STYLE_KEYS):
        slope = float(np.polyfit(x, shares[:, j], 1)[0])
        out.append({"style": key, "label": STYLES[key][0], "label_zh": STYLES[key][1], "slope": round(slope, 4),
                    "series": [{"month": m, "share": round(float(v), 3)} for m, v in zip(months, shares[:, j])]})
    out.sort(key=lambda r: -abs(r["slope"]))
    return out[:6]


def analyze(samples: list[Sample], now: datetime | None = None) -> dict:
    if not samples:
        return {"n_images": 0, "styles": [], "facets": [], "palette": [], "categories": {}, "trend": [],
                "confidence": 0.0}
    now = now or datetime.now(timezone.utc)
    dist = style_distribution(samples, now)
    order = np.argsort(-dist)
    w = {s.id: sample_weight(s, now) for s in samples}
    palette = Counter()
    cats = Counter()
    for s in samples:
        if s.color and s.color != "unknown":
            palette[s.color] += w[s.id]
        if s.category:
            cats[s.category] += 1
    total_color = sum(palette.values()) or 1.0
    by_source = Counter(s.source for s in samples)
    dims_out = []
    with_dims = [s for s in samples if s.dims is not None]
    if with_dims:
        wd = np.array([w[s.id] for s in with_dims])
        D = np.stack([s.dims for s in with_dims])
        mean = (wd[:, None] * D).sum(0) / max(wd.sum(), 1e-9)
        for (key, d), v in zip(DIMENSIONS.items(), mean):
            dims_out.append({"dimension": key, "label": d[0], "label_zh": d[1], "poles": d[2],
                             "value": round(float(v), 3)})
    return {
        "n_images": len(samples),
        "sources": dict(by_source),
        "styles": [{"style": STYLE_KEYS[i], "label": STYLES[STYLE_KEYS[i]][0],
                    "examples": [s.image_url for s in sorted(samples, key=lambda s: -float(s.probs[i]))[:3]
                                 if s.image_url],
                    "label_zh": STYLES[STYLE_KEYS[i]][1],
                    "description": STYLES[STYLE_KEYS[i]][2], "share": round(float(dist[i]), 4)} for i in order],
        "confidence": _confidence(dist, len(samples)),
        "dimensions": dims_out,
        "facets": facets(samples),
        "palette": [{"color": c, "share": round(v / total_color, 3)} for c, v in palette.most_common(6)],
        "categories": dict(cats),
        "trend": trend(samples),
    }


# ── wanted vs owned ──────────────────────────────────────────────────────────

WANTED_SOURCES = {"liked", "saved"}
DUPLICATE_SIM = 0.90


def compare(wanted: list[Sample], owned: list[Sample], now: datetime | None = None) -> dict:
    """Where the style a person aspires to (liked / saved images) differs from what they own.

    * gaps: per style, wanted share - owned share (positive = wanted more than owned)
    * near_duplicates: saved images that look almost the same as something already in the closet
    * recreate: for each saved image, the closest owned pieces, to try the look before buying
    """
    if not wanted or not owned:
        return {"gaps": [], "near_duplicates": [], "recreate": [], "distance": None}
    now = now or datetime.now(timezone.utc)
    w_dist, o_dist = style_distribution(wanted, now), style_distribution(owned, now)
    gap = w_dist - o_dist
    gaps = [{"style": STYLE_KEYS[i], "label": STYLES[STYLE_KEYS[i]][0], "label_zh": STYLES[STYLE_KEYS[i]][1],
             "wanted": round(float(w_dist[i]), 3), "owned": round(float(o_dist[i]), 3),
             "gap": round(float(gap[i]), 3)} for i in np.argsort(-np.abs(gap))[:6]]
    O = np.stack([o.vec for o in owned])
    dups, recreate = [], []
    for s in wanted:
        sims = O @ s.vec
        j = int(sims.argmax())
        if sims[j] >= DUPLICATE_SIM:
            dups.append({"wanted": s.image_url, "owned_id": owned[j].id, "owned": owned[j].image_url,
                         "similarity": round(float(sims[j]), 3)})
        best: dict[str, tuple[float, Sample]] = {}
        for o, sim in zip(owned, sims):
            cat = o.category or "other"
            if cat not in best or sim > best[cat][0]:
                best[cat] = (float(sim), o)
        pieces = sorted(best.values(), key=lambda t: -t[0])[:3]
        recreate.append({"wanted": s.image_url, "pieces": [{"id": o.id, "image_url": o.image_url,
                         "category": o.category, "similarity": round(sim, 3)} for sim, o in pieces]})
    return {"gaps": gaps, "near_duplicates": dups, "recreate": recreate[:12],
            "distance": round(0.5 * float(np.abs(gap).sum()), 3)}
