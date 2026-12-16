"""Experiment 1: how well can single images be classified into styles?

Data: FashionStyle14 (Takagi et al., ICCVW 2017), a sample of 400 images per style.
Compares CLIP zero-shot prompts with a logistic-regression probe on CLIP features, reports top-1 /
top-3 accuracy and per-style F1 on a held-out test split, and saves the probe for the app.

    python research/train_style_probe.py --data /tmp/fs14/dataset
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from common import RESULTS, ROOT, embed_paths
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from smartrobe.ml.embedder import get_embedder
from smartrobe.ml.style_dna import DIMENSIONS, FS14_TO_STYLE, STYLE_KEYS, StyleClassifier

WEIGHTS = ROOT / "backend" / "smartrobe" / "ml" / "weights" / "style_probe.npz"


def topk(probs: np.ndarray, y: np.ndarray, k: int) -> float:
    return float(np.mean([yy in np.argsort(-p)[:k] for p, yy in zip(probs, y)]))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/fs14/dataset")
    ap.add_argument("--cache", default="/tmp/cache/fs14_clip.npz")
    args = ap.parse_args()

    folders = sorted(FS14_TO_STYLE)  # FashionStyle14 folder names
    paths, labels = [], []
    for ci, folder in enumerate(folders):
        for p in sorted((Path(args.data) / folder).glob("*")):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png") and not p.name.startswith("."):
                paths.append(p)
                labels.append(ci)
    y = np.array(labels)
    print(f"{len(paths)} images, {len(folders)} styles")
    X = embed_paths(paths, Path(args.cache))

    idx = np.arange(len(y))
    tr, rest = train_test_split(idx, test_size=0.3, stratify=y, random_state=0)
    va, te = train_test_split(rest, test_size=0.5, stratify=y[rest], random_state=0)
    cols = np.array([STYLE_KEYS.index(FS14_TO_STYLE[f]) for f in folders])  # FS14 class -> app label

    # Zero-shot over the same 14 labels (fair comparison).
    clf0 = StyleClassifier(get_embedder(), weights_path=Path("/nonexistent"))
    zs = clf0.zero_shot(X[te])[:, cols]
    zs_acc, zs_top3 = topk(zs, y[te], 1), topk(zs, y[te], 3)

    scaler = StandardScaler().fit(X[tr])
    best = None
    for C in (0.01, 0.03, 0.1, 0.3, 1.0):
        lr = LogisticRegression(C=C, max_iter=3000).fit(scaler.transform(X[tr]), y[tr])
        acc = lr.score(scaler.transform(X[va]), y[va])
        print(f"  C={C}: val acc {acc:.3f}")
        if best is None or acc > best[0]:
            best = (acc, C, lr)
    _, C, lr = best
    # refit on train+val with the chosen C
    trva = np.concatenate([tr, va])
    scaler = StandardScaler().fit(X[trva])
    lr = LogisticRegression(C=C, max_iter=3000).fit(scaler.transform(X[trva]), y[trva])
    pp = lr.predict_proba(scaler.transform(X[te]))
    pred = pp.argmax(1)
    acc, top3 = float((pred == y[te]).mean()), topk(pp, y[te], 3)
    f1 = f1_score(y[te], pred, average=None)
    cm = confusion_matrix(y[te], pred).tolist()

    # Dimension calibration: standardise raw axis scores over this reference set.
    raw = clf0.raw_dimensions(X)
    result = {
        "dataset": "FashionStyle14 (400 images per style sample)",
        "n_images": len(y), "n_train": len(tr), "n_val": len(va), "n_test": len(te),
        "zero_shot": {"top1": round(zs_acc, 4), "top3": round(zs_top3, 4)},
        "probe": {"C": C, "top1": round(acc, 4), "top3": round(top3, 4)},
        "per_style_f1": {FS14_TO_STYLE[f]: round(float(v), 3) for f, v in zip(folders, f1)},
        "confusion": {"labels": [FS14_TO_STYLE[f] for f in folders], "matrix": cm},
        "reference": {"ResNet50 (Takagi et al.)": 0.72, "fashion-savvy humans": 0.82, "fashion-naive humans": 0.62},
    }
    (RESULTS / "exp1_style_classification.json").write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("zero_shot", "probe", "per_style_f1")}, indent=2))

    WEIGHTS.parent.mkdir(parents=True, exist_ok=True)
    np.savez(
        WEIGHTS, classes=np.array(STYLE_KEYS), probe_cols=cols, dim=np.int64(X.shape[1]),
        W=(lr.coef_).astype(np.float32), b=lr.intercept_.astype(np.float32),
        mean=scaler.mean_.astype(np.float32), scale=scaler.scale_.astype(np.float32),
        alpha=np.float32(0.7), dim_mean=raw.mean(0).astype(np.float32), dim_std=raw.std(0).astype(np.float32),
        test_accuracy=np.float32(acc), test_top3=np.float32(top3),
    )
    print(f"saved {WEIGHTS} ({WEIGHTS.stat().st_size // 1024} KB); dimensions: {list(DIMENSIONS)}")


if __name__ == "__main__":
    main()
