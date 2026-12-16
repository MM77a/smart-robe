"""Experiments 3 and 4 on real Amazon shoppers (Amazon Reviews 2023, Clothing, Shoes & Jewelry).

Each sampled user has 20+ clothing items with timestamps. For every user the first 80% (by time)
is "history" and the last 20% is "future". The question is whether a profile built from the
history describes the future, which needs no style labels and so is not affected by how well the
16 style names fit product photos.

Experiment 3a  Style mix stability: total-variation distance between the 16-style mix of the
               history and of the future, against two baselines (the population average mix, and
               another random user's history).
Experiment 3b  Ranking: each future item is hidden among 100 random catalogue items. Profiles rank
               the 101 candidates; Recall@10, NDCG@10 and AUC are reported for
               - CLIP profile (weighted mean image embedding of the history)
               - Style profile (16-style mix + 5 dimensions; an interpretable 21-number summary)
               - popularity and random baselines.
               Also by history size (last 5/10/20 items) and weighting (uniform / rating / recency).
Experiment 3c  Domain check on product photos: product titles with clear style words ("vintage",
               "gothic", "yoga" ...) are weak labels. Top-1 accuracy of zero-shot, probe and blends
               for several alpha values; the best alpha is stored back into the weights file.
Experiment 4   Style shares by year (purchase timestamp), with the caveat that the sample is not
               representative of all Amazon shoppers.

    python research/amazon_experiments.py --data /tmp/amz
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from common import RESULTS, embed_paths

from smartrobe.ml.embedder import get_embedder
from smartrobe.ml.style_dna import STYLE_KEYS, WEIGHTS_PATH, StyleClassifier

RNG = np.random.default_rng(0)
N_NEG = 100
K = 10

# title keyword -> style (weak labels; only titles that match exactly one style are used)
TITLE_RULES = {
    "retro": r"\b(vintage|retro|1950s|50s|60s|70s|rockabilly)\b",
    "ethnic": r"\b(boho|bohemian|ethnic|kimono|hippie|tribal|embroidered peasant)\b",
    "edgy": r"\b(gothic|goth|punk|rock|studded|moto|biker|steampunk)\b",
    "sporty": r"\b(athletic|yoga|running|workout|gym|training|track)\b",
    "minimal": r"\b(minimalist|basic|essential)\b",
    "elegant": r"\b(elegant|cocktail|evening|formal|gown|prom)\b",
    "lolita": r"\blolita\b",
    "street": r"\b(streetwear|hip hop|oversized hoodie|graphic tee)\b",
    "sweet": r"\b(cute|kawaii|bow|ruffle)\b",
    "dreamy": r"\b(lace|tulle|chiffon|fairy)\b",
    "glam": r"\b(sexy|bodycon|sequin|club|clubwear)\b",
    "classic": r"\b(blazer|trench|oxford|cardigan|chino|polo)\b",
}


def tv(a: np.ndarray, b: np.ndarray) -> float:
    return 0.5 * float(np.abs(a - b).sum())


def ranking_metrics(scores: np.ndarray) -> tuple[float, float, float]:
    """scores[0] is the positive; the rest are negatives."""
    rank = int((scores[1:] > scores[0]).sum() + 0.5 * (scores[1:] == scores[0]).sum())
    hit = float(rank < K)
    ndcg = 1.0 / np.log2(rank + 2) if rank < K else 0.0
    auc = 1.0 - rank / (len(scores) - 1)
    return hit, ndcg, auc


def weights_for(hist: pd.DataFrame, scheme: str) -> np.ndarray:
    if scheme == "uniform":
        return np.ones(len(hist))
    if scheme == "rating":
        return np.clip(hist["rating"].to_numpy() - 2.0, 0.25, 3.0)  # 5 stars -> 3, 1-2 stars -> 0.25
    if scheme == "recency":
        age = (hist["timestamp"].max() - hist["timestamp"].to_numpy()) / 86400.0
        return 0.5 ** (age / 180.0)
    raise ValueError(scheme)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/amz")
    ap.add_argument("--users", type=int, default=800, help="users to evaluate (CLIP on CPU is the bottleneck)")
    ap.add_argument("--no-tune", action="store_true", help="evaluate the weights file as it is (no alpha / scale update)")
    ap.add_argument("--out", default="exp3_4_amazon.json")
    args = ap.parse_args()
    data = Path(args.data)

    items = {}
    for line in open(data / "items.jsonl"):
        d = json.loads(line)
        if (data / "img" / f"{d['parent_asin']}.jpg").exists():
            items[d["parent_asin"]] = d
    inter = pd.read_csv(data / "interactions.csv")
    inter = inter[inter["parent_asin"].isin(items)].sort_values(["user_id", "timestamp"])
    users = [u for u, g in inter.groupby("user_id") if len(g) >= 15]
    users = sorted(RNG.choice(users, size=min(args.users, len(users)), replace=False))
    inter = inter[inter["user_id"].isin(users)]
    asins = sorted(set(inter["parent_asin"]))
    print(f"users {len(users):,}, items with images {len(asins):,}, interactions {len(inter):,}")

    X = embed_paths([data / "img" / f"{a}.jpg" for a in asins], Path("/tmp/cache/amz_clip.npz"))
    idx = {a: i for i, a in enumerate(asins)}
    clf = StyleClassifier(get_embedder())

    # ---- 3c: domain check and alpha tuning on weak title labels -----------------------------
    zs, pr = clf.zero_shot(X), clf.probe(X)
    # items whose titles trained the adapted probe (amazon_adapt.py) are not used to evaluate it
    held = RESULTS / "adapt_train_asins.txt"
    exclude = set(held.read_text().split()) if (args.no_tune and held.exists()) else set()
    labelled = []
    for a in asins:
        if a in exclude:
            continue
        title = (items[a].get("title") or "").lower()
        hits = [s for s, rx in TITLE_RULES.items() if re.search(rx, title)]
        if len(hits) == 1:
            labelled.append((idx[a], STYLE_KEYS.index(hits[0])))
    li = np.array([i for i, _ in labelled])
    ly = np.array([y for _, y in labelled])
    alpha_rows = []
    for alpha in (0.0, 0.3, 0.5, 0.7, 0.85, 1.0):
        p = alpha * pr[li] + (1 - alpha) * zs[li]
        top1 = float((p.argmax(1) == ly).mean())
        top3 = float(np.mean([y in np.argsort(-row)[:3] for row, y in zip(p, ly)]))
        alpha_rows.append({"alpha": alpha, "top1": top1, "top3": top3})
        print(f"  alpha {alpha:.2f}: top1 {top1:.3f} top3 {top3:.3f}")
    best_alpha = clf.alpha if args.no_tune else max(alpha_rows, key=lambda r: (r["top3"] + r["top1"]))["alpha"]
    per_style = {STYLE_KEYS[s]: int(c) for s, c in Counter(ly.tolist()).items()}
    chance = max(per_style.values()) / len(ly)

    # store the tuned alpha and recalibrate the dimension scale on product photos + street snaps
    w = dict(np.load(WEIGHTS_PATH, allow_pickle=False))
    if args.no_tune:
        w["alpha"] = np.float32(clf.alpha)
    else:
        w["alpha"] = np.float32(best_alpha)
    raw = clf.raw_dimensions(X)
    fs14 = np.load("/tmp/cache/fs14_clip.npz", allow_pickle=False)["vecs"]
    raw_all = np.concatenate([raw, clf.raw_dimensions(fs14)])
    w["dim_mean"], w["dim_std"] = raw_all.mean(0).astype(np.float32), raw_all.std(0).astype(np.float32) + 1e-6
    np.savez(WEIGHTS_PATH, **w)
    clf = StyleClassifier(get_embedder())

    P = clf.predict_proba(X)                     # (n_items, 16)
    D = clf.dimensions(X)                        # (n_items, 5) in [-1, 1]
    Xn = X / np.linalg.norm(X, axis=1, keepdims=True)
    pop = Counter()

    # split per user
    splits = {}
    for u, g in inter.groupby("user_id"):
        n_te = max(3, int(round(0.2 * len(g))))
        splits[u] = (g.iloc[:-n_te], g.iloc[-n_te:])
        pop.update(g.iloc[:-n_te]["parent_asin"])
    pop_score = np.array([pop.get(a, 0) for a in asins], dtype=float)

    # ---- 3a: style-mix stability ------------------------------------------------------------
    hist_mix = {u: P[[idx[a] for a in h["parent_asin"]]].mean(0) for u, (h, _) in splits.items()}
    population = np.mean(list(hist_mix.values()), axis=0)
    ulist = list(splits)
    tv_self, tv_pop, tv_other = [], [], []
    top1_same, top3_overlap = [], []
    for u, (h, f) in splits.items():
        fut = P[[idx[a] for a in f["parent_asin"]]].mean(0)
        tv_self.append(tv(hist_mix[u], fut))
        tv_pop.append(tv(population, fut))
        other = ulist[RNG.integers(len(ulist))]
        tv_other.append(tv(hist_mix[other], fut))
        top1_same.append(hist_mix[u].argmax() == fut.argmax())
        top3_overlap.append(len(set(np.argsort(-hist_mix[u])[:3]) & set(np.argsort(-fut)[:3])) / 3)
    exp3a = {
        "users": len(splits),
        "tv_own_history": float(np.mean(tv_self)),
        "tv_population_average": float(np.mean(tv_pop)),
        "tv_random_other_user": float(np.mean(tv_other)),
        "share_users_closer_than_population": float(np.mean(np.array(tv_self) < np.array(tv_pop))),
        "top1_style_same": float(np.mean(top1_same)),
        "top3_overlap": float(np.mean(top3_overlap)),
    }
    print("3a", json.dumps(exp3a, indent=1))

    # ---- 3b: ranking ------------------------------------------------------------------------
    style_feat = np.concatenate([P / np.linalg.norm(P, axis=1, keepdims=True), 0.5 * D / np.sqrt(5)], axis=1)

    def run(n_hist: int | None, scheme: str) -> dict:
        acc = defaultdict(list)
        rng = np.random.default_rng(1)
        for u, (h, f) in splits.items():
            if n_hist is not None:
                if len(h) < n_hist:
                    continue
                h = h.iloc[-n_hist:]
            hi = np.array([idx[a] for a in h["parent_asin"]])
            wts = weights_for(h, scheme)
            prof_clip = (wts[:, None] * Xn[hi]).sum(0)
            prof_style = (wts[:, None] * style_feat[hi]).sum(0)
            seen = set(splits[u][0]["parent_asin"]) | set(f["parent_asin"])
            for a in f["parent_asin"]:
                negs = []
                while len(negs) < N_NEG:
                    c = asins[rng.integers(len(asins))]
                    if c not in seen:
                        negs.append(idx[c])
                cand = np.array([idx[a]] + negs)
                for name, s in (
                    ("clip_profile", Xn[cand] @ prof_clip),
                    ("style_profile", style_feat[cand] @ prof_style),
                    ("popularity", pop_score[cand] + 1e-6 * rng.random(len(cand))),
                    ("random", rng.random(len(cand))),
                ):
                    hit, ndcg, auc = ranking_metrics(s)
                    acc[name + ".recall@10"].append(hit)
                    acc[name + ".ndcg@10"].append(ndcg)
                    acc[name + ".auc"].append(auc)
        out = {k: float(np.mean(v)) for k, v in acc.items()}
        out["n_test_items"] = len(acc["random.auc"])
        return out

    exp3b = {"main (all history, rating weights)": run(None, "rating")}
    for scheme in ("uniform", "recency"):
        exp3b[f"all history, {scheme} weights"] = run(None, scheme)
    for n in (5, 10, 20):
        exp3b[f"last {n} items, rating weights"] = run(n, "rating")
    for k, v in exp3b.items():
        print(k, {m: round(x, 3) for m, x in v.items() if m.endswith("auc") or m.endswith("recall@10")})

    # ---- 4: yearly trend --------------------------------------------------------------------
    inter["year"] = pd.to_datetime(inter["timestamp"], unit="s").dt.year
    yearly = {}
    for y, g in inter.groupby("year"):
        if len(g) < 300:
            continue
        mix = P[[idx[a] for a in g["parent_asin"]]].mean(0)
        yearly[int(y)] = {"n": int(len(g)), **{STYLE_KEYS[i]: float(m) for i, m in enumerate(mix)}}
    years = sorted(yearly)
    slopes = {}
    if len(years) >= 3:
        for s in STYLE_KEYS:
            ys = np.array([yearly[y][s] for y in years])
            slopes[s] = float(np.polyfit(years, ys, 1)[0])

    out = {
        "data": {"users": len(splits), "items": len(asins), "interactions": int(len(inter))},
        "exp3a_style_mix_stability": exp3a,
        "exp3b_ranking": exp3b,
        "exp3c_title_weak_labels": {
            "labelled_items": len(ly), "per_style": per_style, "majority_class_rate": chance,
            "alphas": alpha_rows, "chosen_alpha": best_alpha,
        },
        "exp4_yearly_style_shares": {"years": yearly, "slope_per_year": slopes,
                                     "caveat": "users sampled for 20+ clothing reviews; not representative"},
    }
    (RESULTS / args.out).write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print("saved", RESULTS / args.out)


if __name__ == "__main__":
    main()
