from datetime import datetime, timedelta, timezone

import numpy as np

from smartrobe.ml import recommender as rec
from smartrobe.ml.taste import TasteEvent, behaviour_vector

NOW = datetime(2026, 12, 1, tzinfo=timezone.utc)
rng = np.random.default_rng(0)


def g(id, cat, color="black", formality=2, warmth=2, vec=None, **kw):
    v = vec if vec is not None else rng.standard_normal(8).astype(np.float32)
    return rec.Garment(id, cat, color, formality, warmth, v / np.linalg.norm(v), **kw)


def basic_wardrobe():
    return [
        g("t1", "top", "white"), g("t2", "top", "red"), g("t3", "top", "grey", warmth=3),
        g("b1", "bottom", "navy"), g("b2", "bottom", "beige"),
        g("s1", "shoes", "white"),
        g("o1", "outerwear", "brown", warmth=3),
    ]


def test_outfits_are_complete_and_scored():
    out = rec.recommend(basic_wardrobe(), rec.Profile(), rec.Context(temp_c=18), top_k=3, now=NOW)
    assert len(out) == 3
    for o in out:
        cats = sorted({i[0] for i in o.item_ids})
        assert "t" in cats and "b" in cats and "s" in cats
        assert 0 <= o.score <= 1
        assert o.reasons


def test_hot_weather_drops_warm_items_and_layers():
    out = rec.recommend(basic_wardrobe(), rec.Profile(), rec.Context(temp_c=30), top_k=5, now=NOW)
    ids = {i for o in out for i in o.item_ids}
    assert "t3" not in ids and "o1" not in ids


def test_cold_weather_requires_a_layer():
    out = rec.recommend(basic_wardrobe(), rec.Profile(), rec.Context(temp_c=3), top_k=3, now=NOW)
    assert all("o1" in o.item_ids for o in out)


def test_formal_occasion_filters_casual_pieces():
    w = [g("t1", "top", formality=1), g("t2", "top", formality=3), g("b1", "bottom", formality=3)]
    out = rec.recommend(w, rec.Profile(), rec.Context(occasion="formal"), top_k=2, now=NOW)
    assert out and all("t1" not in o.item_ids for o in out)


def test_disliked_combination_is_not_suggested_again():
    w = [g("t1", "top"), g("t2", "top"), g("b1", "bottom")]
    prof = rec.Profile(disliked_sets={frozenset({"t1", "b1"})})
    out = rec.recommend(w, prof, rec.Context(), top_k=3, now=NOW)
    assert [o.item_ids for o in out] == [["t2", "b1"]]


def test_rotation_prefers_forgotten_items():
    v = np.ones(8, np.float32)
    w = [
        g("worn", "top", vec=v, wear_count=20, last_worn_at=NOW - timedelta(days=1)),
        g("forgotten", "top", vec=v, wear_count=0),
        g("b1", "bottom", vec=v),
    ]
    out = rec.recommend(w, rec.Profile(), rec.Context(), top_k=1, now=NOW)
    assert out[0].item_ids[0] == "forgotten"
    assert any("Brings back" in r for r in out[0].reasons)


def test_taste_vector_steers_ranking():
    a, b = np.eye(8, dtype=np.float32)[0], np.eye(8, dtype=np.float32)[1]
    w = [g("ta", "top", vec=a), g("tb", "top", vec=b), g("b1", "bottom", vec=(a + b))]
    for target, want in ((a, "ta"), (b, "tb")):
        out = rec.recommend(w, rec.Profile(learned_vec=target), rec.Context(), top_k=1, now=NOW)
        assert out[0].item_ids[0] == want


def test_mmr_diversifies():
    w = [g(f"t{i}", "top") for i in range(4)] + [g("b1", "bottom"), g("b2", "bottom")]
    out = rec.recommend(w, rec.Profile(), rec.Context(), top_k=3, now=NOW)
    assert len({o.item_ids[0] for o in out}) == 3


def test_color_harmony_rules():
    assert rec.color_harmony("navy", "red") == 1.0
    assert rec.color_harmony("red", "orange") > rec.color_harmony("red", "purple")
    assert rec.color_harmony("blue", "orange") > rec.color_harmony("green", "purple")


def test_behaviour_vector_decays_and_signs():
    a, b = np.eye(4, dtype=np.float32)[0], np.eye(4, dtype=np.float32)[1]
    old_like = TasteEvent("like", a[None], NOW - timedelta(days=120))
    new_like = TasteEvent("like", b[None], NOW)
    v = behaviour_vector([old_like, new_like], 4, now=NOW)
    assert v[1] > 0.9  # recent taste dominates
    v = behaviour_vector([TasteEvent("dislike", a[None], NOW)], 4, now=NOW)
    assert v[0] < 0
    assert behaviour_vector([], 4, now=NOW) is None
