"""Constrained multimodal compatibility modelling: build whole outfits from what you own.

Pipeline for one request (occasion + temperature):

1. Hard constraints filter garments that do not fit the occasion's formality or the weather.
2. Every remaining garment gets a *unary* score, a weighted sum of z-scored signals:
   taste from the style test, taste learned from behaviour, CLIP similarity to the occasion,
   warmth fit, colour preference and a rotation bonus for garments you have not worn lately
   (the sustainability goal: wear what you own more often).
3. Candidate outfits are enumerated from templates (top+bottom+shoes, dress+shoes, plus a layer
   when it is cold) and get a *pairwise* compatibility score: colour harmony, visual style
   coherence (embedding cosine) and formality consistency.
4. Maximal Marginal Relevance picks a diverse top-k so the suggestions do not all share one item.
"""
from __future__ import annotations

import colorsys
import itertools
import math
from dataclasses import dataclass, field
from datetime import datetime, timezone

import numpy as np

from .tagging import NEUTRALS, PALETTE

OCCASIONS = {
    "casual": ((1, 2), "a relaxed casual everyday outfit"),
    "work": ((2, 3), "a professional outfit for the office"),
    "formal": ((3, 3), "a formal elegant outfit for an evening event"),
    "date": ((2, 3), "a stylish outfit for a dinner date"),
    "sport": ((1, 1), "a sporty athletic outfit for exercise"),
}

WEIGHTS = {
    "taste": 1.0,      # style-test profile
    "learned": 1.2,    # behaviour profile (only once the user has interacted)
    "occasion": 0.8,
    "weather": 0.8,
    "color_pref": 0.4,
    "rotation": 0.6,
    "harmony": 1.0,
    "coherence": 0.6,
    "formality_gap": 0.6,
}


@dataclass
class Garment:
    id: str
    category: str
    color: str
    formality: int
    warmth: int
    vec: np.ndarray | None
    name: str = ""
    wear_count: int = 0
    last_worn_at: datetime | None = None


@dataclass
class Profile:
    quiz_vec: np.ndarray | None = None
    learned_vec: np.ndarray | None = None
    liked_colors: set[str] = field(default_factory=set)
    disliked_sets: set[frozenset[str]] = field(default_factory=set)


@dataclass
class Context:
    occasion: str = "casual"
    temp_c: float | None = None
    rain: bool = False
    occasion_vec: np.ndarray | None = None  # text embedding of the occasion, when multimodal


@dataclass
class Outfit:
    item_ids: list[str]
    score: float
    breakdown: dict[str, float]
    reasons: list[str]


# ── helpers ──────────────────────────────────────────────────────────────────

def target_warmth(temp_c: float | None) -> float:
    if temp_c is None:
        return 2.0
    return float(np.clip(3.0 - (temp_c - 5.0) / 10.0, 1.0, 3.0))  # 5°C→3, 15°C→2, 25°C→1


def layer_needed(temp_c: float | None) -> str:
    if temp_c is None:
        return "optional"
    if temp_c < 16:
        return "required"
    if temp_c < 22:
        return "optional"
    return "never"


def _hue(color: str) -> float | None:
    rgb = PALETTE.get(color)
    if rgb is None:
        return None
    return colorsys.rgb_to_hsv(*(c / 255 for c in rgb))[0] * 360


def color_harmony(a: str, b: str) -> float:
    if a in NEUTRALS or b in NEUTRALS or "unknown" in (a, b):
        return 1.0
    if a == b:
        return 0.6  # tonal / monochrome
    ha, hb = _hue(a), _hue(b)
    if ha is None or hb is None:
        return 0.5
    d = abs(ha - hb) % 360
    d = min(d, 360 - d)
    if d <= 40:
        return 0.8  # analogous
    if d >= 150:
        return 0.7  # complementary
    return 0.25


def _z(values: dict[str, float]) -> dict[str, float]:
    if not values:
        return {}
    arr = np.array(list(values.values()), dtype=np.float64)
    sd = arr.std()
    if sd < 1e-9:
        return {k: 0.0 for k in values}
    return {k: float((v - arr.mean()) / sd) for k, v in values.items()}


def _days_since(t: datetime | None, now: datetime) -> float:
    if t is None:
        return 60.0
    t = t if t.tzinfo else t.replace(tzinfo=timezone.utc)
    return max((now - t).total_seconds() / 86400, 0.0)


def item_fits(g: Garment, ctx: Context) -> bool:
    lo, hi = OCCASIONS.get(ctx.occasion, OCCASIONS["casual"])[0]
    if g.category != "shoes" and not (lo - 1 <= g.formality <= hi + 1):
        return False  # one level of tolerance; exact fit is rewarded in scoring
    if ctx.temp_c is not None:
        if ctx.temp_c >= 24 and g.warmth == 3:
            return False
        if g.category == "outerwear" and layer_needed(ctx.temp_c) == "never":
            return False
    return True


# ── main entry point ─────────────────────────────────────────────────────────

def recommend(
    garments: list[Garment],
    profile: Profile,
    ctx: Context,
    top_k: int = 3,
    per_category: int = 8,
    now: datetime | None = None,
) -> list[Outfit]:
    now = now or datetime.now(timezone.utc)
    lo, hi = OCCASIONS.get(ctx.occasion, OCCASIONS["casual"])[0]
    pool = [g for g in garments if item_fits(g, ctx)]
    by_id = {g.id: g for g in pool}
    if not pool:
        return []

    # ── unary signals, z-scored over the candidate pool ──
    signals: dict[str, dict[str, float]] = {}
    with_vec = [g for g in pool if g.vec is not None]
    if profile.quiz_vec is not None and with_vec:
        signals["taste"] = _z({g.id: float(g.vec @ profile.quiz_vec) for g in with_vec})
    if profile.learned_vec is not None and with_vec:
        signals["learned"] = _z({g.id: float(g.vec @ profile.learned_vec) for g in with_vec})
    if ctx.occasion_vec is not None and with_vec:
        signals["occasion"] = _z({g.id: float(g.vec @ ctx.occasion_vec) for g in with_vec})
    tw = target_warmth(ctx.temp_c)
    signals["weather"] = {
        g.id: -abs(g.warmth - tw) + (0.5 if ctx.rain and g.category == "outerwear" else 0.0) for g in pool
    }
    signals["formality_fit"] = {g.id: 0.0 if lo <= g.formality <= hi else -1.0 for g in pool}
    signals["color_pref"] = {g.id: 1.0 if g.color in profile.liked_colors else 0.0 for g in pool}
    signals["rotation"] = _z({
        g.id: min(_days_since(g.last_worn_at, now), 30) / 30 + 1 / (1 + g.wear_count) for g in pool
    })

    def unary(gid: str) -> tuple[float, dict[str, float]]:
        parts = {k: v.get(gid, 0.0) for k, v in signals.items()}
        total = sum(WEIGHTS.get(k, 1.0) * v for k, v in parts.items())
        return total, parts

    unary_score = {g.id: unary(g.id)[0] for g in pool}

    # ── candidate generation from templates ──
    cats: dict[str, list[Garment]] = {}
    for g in pool:
        cats.setdefault(g.category, []).append(g)
    for c in cats:
        cats[c].sort(key=lambda g: unary_score[g.id], reverse=True)
        cats[c] = cats[c][:per_category]

    layer = layer_needed(ctx.temp_c)
    layer_opts: list[Garment | None] = []
    if layer != "never":
        layer_opts += cats.get("outerwear", [])
    if layer != "required" or not cats.get("outerwear"):
        layer_opts.append(None)
    shoes_opts: list[Garment | None] = cats.get("shoes", []) or [None]

    bases: list[tuple[Garment, ...]] = [
        (t, b) for t, b in itertools.product(cats.get("top", []), cats.get("bottom", []))
    ] + [(d,) for d in cats.get("dress", [])]

    # Pairwise style coherence is z-scored over all garment pairs that can co-occur.
    vec_pairs = {}
    for a, b in itertools.combinations([g for g in pool if g.vec is not None], 2):
        vec_pairs[frozenset((a.id, b.id))] = float(a.vec @ b.vec)
    coh_z = _z({"|".join(sorted(k)): v for k, v in vec_pairs.items()})

    scored: list[Outfit] = []
    for base, shoe, outer in itertools.product(bases, shoes_opts, layer_opts):
        parts = [g for g in (*base, shoe, outer) if g is not None]
        ids = [g.id for g in parts]
        if frozenset(ids) in profile.disliked_sets:
            continue
        pairs = list(itertools.combinations(parts, 2))
        harmony = float(np.mean([color_harmony(a.color, b.color) for a, b in pairs])) if pairs else 1.0
        coherence = float(np.mean([coh_z.get("|".join(sorted((a.id, b.id))), 0.0) for a, b in pairs])) if pairs else 0.0
        fgap = float(np.mean([abs(a.formality - b.formality) for a, b in pairs if "shoes" not in (a.category, b.category)] or [0.0]))
        u_parts = [unary(g.id)[1] for g in parts]
        mean_parts = {k: float(np.mean([p[k] for p in u_parts])) for k in u_parts[0]}
        u = float(np.mean([unary_score[g.id] for g in parts]))
        pair_score = WEIGHTS["harmony"] * (harmony - 0.7) * 3 + WEIGHTS["coherence"] * coherence - WEIGHTS["formality_gap"] * fgap
        layer_bonus = 0.0
        if layer == "required" and outer is None and cats.get("outerwear"):
            layer_bonus = -2.0
        if shoe is None and cats.get("shoes"):
            layer_bonus -= 2.0
        total = u + pair_score + layer_bonus
        breakdown = {**{k: round(v, 3) for k, v in mean_parts.items()},
                     "harmony": round(harmony, 3), "coherence": round(coherence, 3), "formality_gap": round(fgap, 3)}
        scored.append(Outfit(ids, total, breakdown, []))

    if not scored:
        return []
    scored.sort(key=lambda o: o.score, reverse=True)
    picked = _mmr(scored[:200], top_k)
    for o in picked:
        o.reasons = _explain(o, by_id, ctx, profile, now)
        o.score = round(1 / (1 + math.exp(-o.score / 2)), 3)  # squash to 0..1 for display
    return picked


def _mmr(cands: list[Outfit], k: int, lam: float = 0.5) -> list[Outfit]:
    if not cands:
        return []
    lo, hi = cands[-1].score, cands[0].score
    rel = {id(c): (c.score - lo) / (hi - lo + 1e-9) for c in cands}
    chosen: list[Outfit] = []
    rest = list(cands)
    while rest and len(chosen) < k:
        def mmr(c: Outfit) -> float:
            overlap = sum(len(set(c.item_ids) & set(s.item_ids)) / len(c.item_ids) for s in chosen)
            return lam * rel[id(c)] - (1 - lam) * overlap
        best = max(rest, key=mmr)
        chosen.append(best)
        rest.remove(best)
    return chosen


def _explain(o: Outfit, by_id: dict[str, Garment], ctx: Context, profile: Profile, now: datetime) -> list[str]:
    parts = [by_id[i] for i in o.item_ids]
    reasons: list[str] = []
    colors = sorted({g.color for g in parts if g.color != "unknown"})
    if o.breakdown.get("harmony", 0) >= 0.95 and len(colors) > 1:
        reasons.append(f"{' + '.join(colors)}: anchored by neutrals")
    elif o.breakdown.get("harmony", 0) >= 0.7 and len(colors) > 1:
        reasons.append(f"{' + '.join(colors)} work together")
    if ctx.temp_c is not None:
        has_layer = any(g.category == "outerwear" for g in parts)
        reasons.append(f"Suits {ctx.temp_c:.0f}°C" + (" with a layer on top" if has_layer else ""))
    if o.breakdown.get("learned", 0) > 0.3:
        reasons.append("Close to outfits you liked or wore")
    elif o.breakdown.get("taste", 0) > 0.3:
        reasons.append("Matches your style profile")
    # Only nudge towards forgotten pieces once there is a wear history to compare against.
    has_history = any(g.last_worn_at is not None for g in by_id.values())
    forgotten = [g for g in parts if has_history and _days_since(g.last_worn_at, now) >= 21]
    if forgotten:
        g = max(forgotten, key=lambda g: _days_since(g.last_worn_at, now))
        label = g.name or f"{g.color} {g.category}"
        reasons.append(f"Brings back your {label}" + (" (never worn yet)" if g.last_worn_at is None else ""))
    fav = [g.color for g in parts if g.color in profile.liked_colors]
    if fav:
        reasons.append(f"Features a colour you love ({fav[0]})")
    return reasons[:4]
