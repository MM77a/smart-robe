"""Experiment 2: how many images does it take to recover a person's style mix?

Simulated people with a known style mix (1-3 styles, Dirichlet weights, plus 10% images from other
styles as noise) "upload" n images drawn from the held-out FashionStyle14 test split. Their profile
is the average of the per-image probabilities (soft aggregation) and is compared with the true mix.
Baseline: count each image's single most likely style (hard aggregation).

    python research/simulate_personas.py      # after train_style_probe.py
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from common import RESULTS, embed_paths  # noqa: F401  (sets sys.path)
from sklearn.model_selection import train_test_split

from smartrobe.ml.embedder import get_embedder
from smartrobe.ml.style_dna import FS14_TO_STYLE, StyleClassifier

N_IMAGES = (3, 5, 10, 20, 50, 100)
PERSONAS = 400
NOISE = 0.10


def main() -> None:
    data = np.load("/tmp/cache/fs14_clip.npz", allow_pickle=False)
    keys, X = data["keys"], data["vecs"]
    folders = sorted(FS14_TO_STYLE)
    y = np.array([folders.index(Path(k).parent.name) for k in keys])
    idx = np.arange(len(y))
    _, rest = train_test_split(idx, test_size=0.3, stratify=y, random_state=0)
    _, te = train_test_split(rest, test_size=0.5, stratify=y[rest], random_state=0)  # same split as exp 1

    clf = StyleClassifier(get_embedder())
    assert clf.mode == "probe", "run train_style_probe.py first"
    cols = clf.probe_cols
    P = clf.probe(X[te])[:, cols]          # (n_test, 14) probe probabilities, FS14 order
    Z = clf.zero_shot(X[te])[:, cols]
    Z = Z / Z.sum(1, keepdims=True)
    yt = y[te]
    by_style = {c: np.flatnonzero(yt == c) for c in range(len(folders))}
    K = len(folders)
    rng = np.random.default_rng(0)

    def run(probs: np.ndarray, hard: bool):
        rows = []
        for n in N_IMAGES:
            tv, hit1, recall = [], [], []
            for _ in range(PERSONAS):
                k = rng.integers(1, 4)
                styles = rng.choice(K, size=k, replace=False)
                w = rng.dirichlet(np.ones(k))
                true = np.full(K, NOISE / K)
                true[styles] += (1 - NOISE) * w
                draws = rng.choice(K, size=n, p=true)
                chosen = np.array([rng.choice(by_style[c]) for c in draws])
                if hard:
                    est = np.bincount(probs[chosen].argmax(1), minlength=K) / n
                else:
                    est = probs[chosen].mean(0)
                tv.append(0.5 * np.abs(est - true).sum())
                hit1.append(est.argmax() == true.argmax())
                top = set(np.argsort(-est)[:k])
                recall.append(len(top & set(styles)) / k)
            rows.append({"n_images": n, "total_variation": round(float(np.mean(tv)), 4),
                         "top1_match": round(float(np.mean(hit1)), 4), "style_recall": round(float(np.mean(recall)), 4)})
        return rows

    result = {
        "setup": f"{PERSONAS} simulated people per size; 1-3 styles each, Dirichlet(1) weights, {int(NOISE*100)}% noise; "
                 f"images from the held-out FashionStyle14 test split ({len(te)} images)",
        "metrics": {
            "total_variation": "distance between estimated and true style mix, 0 = identical, 1 = disjoint",
            "top1_match": "share of people whose main style is identified",
            "style_recall": "share of a person's true styles found among the estimate's top-k (k = their number of styles)",
        },
        "probe_soft": run(P, hard=False),
        "probe_hard": run(P, hard=True),
        "zero_shot_soft": run(Z, hard=False),
    }
    (RESULTS / "exp2_personas.json").write_text(json.dumps(result, indent=2))
    for name in ("probe_soft", "probe_hard", "zero_shot_soft"):
        print(name)
        for r in result[name]:
            print("  ", r)


if __name__ == "__main__":
    main()
