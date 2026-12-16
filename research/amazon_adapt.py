"""Experiment 3d: adapt the style probe to product photos with weak labels from Amazon titles.

Experiment 3c showed the FashionStyle14 probe (street snaps) does not transfer to white-background
product photos. Here the probe is retrained on both domains at once:
  * FashionStyle14 train split (street photos, 14 styles, human labels)
  * Amazon items whose title names exactly one style ("vintage", "yoga", "lace" ...), half of them;
    the other half is held out for testing. This adds Minimal and Sporty, which FS14 lacks.
Both domains get equal total weight. Reported: top-1 / top-3 / macro-F1 on the held-out Amazon half
and on the FS14 test split, against zero-shot and the street-only probe. The adapted probe replaces
the weights file, and amazon_experiments.py --no-tune re-runs experiments 3a-3c and 4 with it.

    python research/amazon_adapt.py --data /tmp/amz
    python research/amazon_experiments.py --data /tmp/amz --no-tune --out exp3_4_amazon_adapted.json
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import numpy as np
from amazon_experiments import TITLE_RULES
from common import RESULTS
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from smartrobe.ml.embedder import get_embedder
from smartrobe.ml.style_dna import FS14_TO_STYLE, STYLE_KEYS, WEIGHTS_PATH, StyleClassifier


def scores(p: np.ndarray, y: np.ndarray) -> dict:
    top3 = np.argsort(-p, axis=1)[:, :3]
    return {"top1": round(float((p.argmax(1) == y).mean()), 4),
            "top3": round(float(np.mean([t in row for t, row in zip(y, top3)])), 4),
            "macro_f1": round(float(f1_score(y, p.argmax(1), average="macro")), 4)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/amz")
    args = ap.parse_args()
    data = Path(args.data)

    # FS14: same split as experiment 1
    fs = np.load("/tmp/cache/fs14_clip.npz", allow_pickle=False)
    folders = sorted(FS14_TO_STYLE)
    yf = np.array([STYLE_KEYS.index(FS14_TO_STYLE[Path(k).parent.name]) for k in fs["keys"]])
    Xf = fs["vecs"]
    yfold = np.array([folders.index(Path(k).parent.name) for k in fs["keys"]])  # exp 1 stratifies on these
    idx = np.arange(len(yf))
    trf, rest = train_test_split(idx, test_size=0.3, stratify=yfold, random_state=0)
    vaf, tef = train_test_split(rest, test_size=0.5, stratify=yfold[rest], random_state=0)
    assert len(folders) == 14

    # Amazon: weak labels from titles
    am = np.load("/tmp/cache/amz_clip.npz", allow_pickle=False)
    akeys = [Path(k).stem for k in am["keys"]]
    titles = {}
    for line in open(data / "items.jsonl"):
        d = json.loads(line)
        titles[d["parent_asin"]] = (d.get("title") or "").lower()
    rows = []
    for i, a in enumerate(akeys):
        hits = [s for s, rx in TITLE_RULES.items() if re.search(rx, titles.get(a, ""))]
        if len(hits) == 1:
            rows.append((i, STYLE_KEYS.index(hits[0])))
    ai = np.array([r[0] for r in rows])
    ay = np.array([r[1] for r in rows])
    keep = np.isin(ay, [c for c in np.unique(ay) if (ay == c).sum() >= 20])   # drop near-empty classes
    ai, ay = ai[keep], ay[keep]
    a_tr, a_te = train_test_split(np.arange(len(ai)), test_size=0.5, stratify=ay, random_state=0)
    a_tr, a_va = train_test_split(a_tr, test_size=0.2, stratify=ay[a_tr], random_state=0)
    (RESULTS / "adapt_train_asins.txt").write_text("\n".join(akeys[ai[j]] for j in np.r_[a_tr, a_va]))

    Xa = am["vecs"]
    X_tr = np.concatenate([Xf[trf], Xa[ai[a_tr]]])
    y_tr = np.concatenate([yf[trf], ay[a_tr]])
    w_tr = np.concatenate([np.full(len(trf), 0.5 / len(trf)), np.full(len(a_tr), 0.5 / len(a_tr))])
    w_tr *= len(w_tr)

    classes = np.unique(y_tr)
    scaler = StandardScaler().fit(X_tr)
    emb = get_embedder()
    base = StyleClassifier(emb)                      # current weights: street-only probe
    zs = lambda X: base.zero_shot(X)                 # noqa: E731

    def probs(lr, X):
        out = np.zeros((len(X), len(STYLE_KEYS)), np.float32)
        out[:, classes] = lr.predict_proba(scaler.transform(X))
        return out

    best = None
    for C in (0.003, 0.01, 0.03, 0.1):
        lr = LogisticRegression(C=C, max_iter=4000).fit(scaler.transform(X_tr), y_tr, sample_weight=w_tr)
        pa, pf = probs(lr, Xa[ai[a_va]]), probs(lr, Xf[vaf])
        for alpha in (0.5, 0.7, 0.85, 1.0):
            sa = scores(alpha * pa + (1 - alpha) * zs(Xa[ai[a_va]]), ay[a_va])["top1"]
            sf = scores(alpha * pf + (1 - alpha) * zs(Xf[vaf]), yf[vaf])["top1"]
            if best is None or sa + sf > best[0]:
                best = (sa + sf, C, alpha, lr)
    _, C, alpha, lr = best
    print(f"chosen C={C} alpha={alpha}")

    def blend(X, a):
        return a * probs(lr, X) + (1 - a) * zs(X)

    report = {
        "amazon_weak_labels": {"train": int(len(a_tr)), "val": int(len(a_va)), "test": int(len(a_te)),
                               "majority_class_rate": round(float(np.bincount(ay[a_te]).max() / len(a_te)), 4)},
        "chosen": {"C": C, "alpha": alpha},
        "amazon_test": {
            "zero_shot": scores(zs(Xa[ai[a_te]]), ay[a_te]),
            "street_only_probe": scores(base.probe(Xa[ai[a_te]]), ay[a_te]),
            "adapted_probe_blend": scores(blend(Xa[ai[a_te]], alpha), ay[a_te]),
        },
        "fs14_test": {
            "zero_shot": scores(zs(Xf[tef]), yf[tef]),
            "street_only_probe": scores(base.probe(Xf[tef]), yf[tef]),
            "adapted_probe_blend": scores(blend(Xf[tef], alpha), yf[tef]),
        },
    }
    print(json.dumps(report, indent=1))
    (RESULTS / "exp3d_domain_adaptation.json").write_text(json.dumps(report, indent=2))

    w = dict(np.load(WEIGHTS_PATH, allow_pickle=False))
    w.update(probe_cols=classes.astype(np.int64), W=lr.coef_.astype(np.float32),
             b=lr.intercept_.astype(np.float32), mean=scaler.mean_.astype(np.float32),
             scale=scaler.scale_.astype(np.float32), alpha=np.float32(alpha),
             test_accuracy=np.float32(report["fs14_test"]["adapted_probe_blend"]["top1"]),
             test_top3=np.float32(report["fs14_test"]["adapted_probe_blend"]["top3"]),
             product_test_accuracy=np.float32(report["amazon_test"]["adapted_probe_blend"]["top1"]))
    np.savez(WEIGHTS_PATH, **w)
    print("saved", WEIGHTS_PATH)


if __name__ == "__main__":
    main()
