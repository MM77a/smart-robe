"""Automatic garment attributes.

* Colour: K-Means over the garment's pixels, the largest cluster is named against a palette
  in CIE-Lab space (perceptual distance).
* Category, formality, warmth and style words: CLIP zero-shot classification – the image vector
  is compared with text prompts such as "a photo of a wool coat". Users can correct any tag.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image

from .embedder import Embedder

CATEGORIES = ("top", "bottom", "dress", "outerwear", "shoes")

CATEGORY_PROMPTS: dict[str, list[str]] = {
    "top": ["a t-shirt", "a shirt", "a blouse", "a sweater", "a hoodie", "a tank top", "a polo shirt"],
    "bottom": ["a pair of jeans", "a pair of trousers", "a skirt", "a pair of shorts", "a pair of pants"],
    "dress": ["a dress", "a jumpsuit"],
    "outerwear": ["a coat", "a jacket", "a zip-up track jacket", "a denim jacket", "a blazer", "a trench coat", "a puffer jacket", "a cardigan"],
    "shoes": ["a pair of sneakers", "a pair of shoes", "a pair of boots", "a pair of heels", "a pair of sandals"],
}

FORMALITY_PROMPTS = {
    1: "a casual everyday clothing item for relaxing",
    2: "a smart casual clothing item",
    3: "a formal elegant clothing item for business or evening events",
}

WARMTH_PROMPTS = {
    1: "light thin clothing for hot summer weather",
    2: "clothing for mild spring or autumn weather",
    3: "thick warm clothing for cold winter weather",
}

STYLE_WORDS = (
    "minimalist", "streetwear", "vintage", "elegant", "sporty", "bohemian", "preppy", "edgy", "romantic", "business",
)

# Named colours used for display, colour preferences and harmony rules.
PALETTE: dict[str, tuple[int, int, int]] = {
    "black": (25, 25, 25), "white": (245, 245, 245), "grey": (128, 128, 128), "beige": (220, 200, 165),
    "brown": (110, 70, 40), "navy": (30, 40, 80), "blue": (45, 125, 210), "light blue": (150, 190, 230),
    "green": (50, 130, 60), "olive": (110, 110, 50), "red": (190, 30, 40), "burgundy": (90, 30, 40),
    "pink": (235, 150, 180), "orange": (235, 130, 40), "yellow": (240, 210, 60), "purple": (110, 60, 150),
    "cream": (245, 235, 210), "denim": (75, 100, 140),
}
NEUTRALS = {"black", "white", "grey", "beige", "brown", "navy", "cream", "denim"}


@dataclass
class Tags:
    category: str | None = None
    color: str = "unknown"
    color_rgb: list[int] | None = None
    formality: int = 2
    warmth: int = 2
    styles: list[str] = field(default_factory=list)
    confidence: dict = field(default_factory=dict)


def _srgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    c = rgb.astype(np.float64) / 255
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    m = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


_PALETTE_NAMES = list(PALETTE)
_PALETTE_LAB = _srgb_to_lab(np.array([PALETTE[n] for n in _PALETTE_NAMES]))


def name_color(rgb) -> str:
    d = np.linalg.norm(_PALETTE_LAB - _srgb_to_lab(np.asarray(rgb)), axis=1)
    return _PALETTE_NAMES[int(d.argmin())]


def dominant_color(cutout: Image.Image, k: int = 3) -> tuple[str, list[int]]:
    from sklearn.cluster import KMeans

    small = cutout.convert("RGBA").copy()
    small.thumbnail((96, 96))
    arr = np.asarray(small).reshape(-1, 4)
    px = arr[arr[:, 3] > 127][:, :3]
    if len(px) < 10:
        px = arr[:, :3]
    k = min(k, len(np.unique(px, axis=0)))
    km = KMeans(n_clusters=max(k, 1), n_init=3, random_state=0).fit(px.astype(np.float32))
    center = km.cluster_centers_[np.bincount(km.labels_).argmax()]
    rgb = [int(round(v)) for v in center]
    return name_color(rgb), rgb


def _zero_shot(img_vec: np.ndarray, embedder: Embedder, prompts: list[str]) -> np.ndarray:
    txt = embedder.embed_texts([f"a photo of {p}" if p.startswith("a ") else p for p in prompts])
    logits = 100.0 * txt @ img_vec
    e = np.exp(logits - logits.max())
    return e / e.sum()


def auto_tags(cutout: Image.Image, img_vec: np.ndarray, embedder: Embedder) -> Tags:
    color, rgb = dominant_color(cutout)
    tags = Tags(color=color, color_rgb=rgb)
    if not embedder.multimodal:
        return tags  # no semantics without CLIP: the user picks the category

    flat = [(cat, p) for cat, ps in CATEGORY_PROMPTS.items() for p in ps]
    probs = _zero_shot(img_vec, embedder, [p for _, p in flat])
    per_cat = {c: float(sum(p for (cc, _), p in zip(flat, probs) if cc == c)) for c in CATEGORIES}
    tags.category = max(per_cat, key=per_cat.get)
    best_prompt = flat[int(probs.argmax())][1]

    f = _zero_shot(img_vec, embedder, list(FORMALITY_PROMPTS.values()))
    w = _zero_shot(img_vec, embedder, list(WARMTH_PROMPTS.values()))
    tags.formality = int(round(float(f @ np.array([1, 2, 3]))))
    tags.warmth = int(round(float(w @ np.array([1, 2, 3]))))

    s = _zero_shot(img_vec, embedder, [f"a {word} style clothing item" for word in STYLE_WORDS])
    order = np.argsort(-s)
    tags.styles = [STYLE_WORDS[i] for i in order[:2]]
    tags.confidence = {
        "category": {k: round(v, 3) for k, v in per_cat.items()},
        "kind": best_prompt.removeprefix("a pair of ").removeprefix("a "),
        "formality": round(float(f @ np.array([1, 2, 3])), 2),
        "warmth": round(float(w @ np.array([1, 2, 3])), 2),
    }
    return tags
