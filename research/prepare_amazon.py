"""Build the Amazon real-user sample used by the personal-style experiments.

Source: Amazon Reviews 2023 (McAuley Lab), category Clothing_Shoes_and_Jewelry, 5-core split.
Steps (streamed, nothing large is kept on disk):
  1. read user/item/rating/timestamp rows, keep users with >= MIN_ITEMS clothing interactions,
     sample N_USERS of them;
  2. scan the item metadata file once and keep title, categories, price and the main image URL
     of the items those users interacted with (clothing and shoes only, no jewelry/watches);
  3. download each item's main image (Amazon "large", ~500 px).

    python research/prepare_amazon.py --out /tmp/amz --users 1500
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import random
import re
import sys
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = "https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/resolve/main"
RATINGS = f"{BASE}/benchmark/5core/rating_only/Clothing_Shoes_and_Jewelry.csv"
META = f"{BASE}/raw/meta_categories/meta_Clothing_Shoes_and_Jewelry.jsonl"
SKIP_CATEGORIES = ("Jewelry", "Watches", "Luggage", "Accessories", "Costumes", "Uniforms", "Baby")


def stream_lines(url: str):
    with urllib.request.urlopen(url) as r:
        yield from io.TextIOWrapper(r, encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="/tmp/amz")
    ap.add_argument("--users", type=int, default=1500)
    ap.add_argument("--min-items", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    out = Path(args.out)
    (out / "img").mkdir(parents=True, exist_ok=True)

    # 1. interactions
    rows = defaultdict(list)
    reader = csv.reader(stream_lines(RATINGS))
    next(reader)
    for n, (user, item, rating, ts) in enumerate(reader):
        rows[user].append((item, float(rating), int(ts) // 1000))
        if n % 5_000_000 == 0:
            print(f"  ratings read: {n:,}", flush=True)
    eligible = sorted(u for u, r in rows.items() if len(r) >= args.min_items * 1.5)  # headroom for filtering
    print(f"users: {len(rows):,}, eligible: {len(eligible):,}")
    random.seed(args.seed)
    users = random.sample(eligible, min(args.users * 2, len(eligible)))
    wanted = {item for u in users for item, _, _ in rows[u]}
    print(f"sampled {len(users):,} candidate users, {len(wanted):,} items")

    # 2. metadata (one streamed pass, regex pre-filter so only wanted lines are parsed)
    pat = re.compile(r'"parent_asin": "([A-Z0-9]+)"')
    meta = {}
    for n, line in enumerate(stream_lines(META)):
        m = pat.search(line)
        if m and m.group(1) in wanted:
            d = json.loads(line)
            cats = d.get("categories") or []
            img = next((i.get("large") for i in d.get("images") or [] if i.get("variant") == "MAIN"), None)
            if not img or any(c in SKIP_CATEGORIES for c in cats):
                continue
            meta[d["parent_asin"]] = {
                "title": d.get("title"), "categories": cats, "price": d.get("price"),
                "store": d.get("store"), "rating_number": d.get("rating_number"), "image": img,
            }
        if n % 1_000_000 == 0:
            print(f"  meta lines: {n:,}, kept {len(meta):,}", flush=True)

    # keep users who still have enough clothing items, then the first N of them
    final = {}
    for u in users:
        hist = sorted((r for r in rows[u] if r[0] in meta), key=lambda r: r[2])
        if len(hist) >= args.min_items:
            final[u] = hist
        if len(final) >= args.users:
            break
    items = {i for h in final.values() for i, _, _ in h}
    print(f"final users: {len(final):,}, items: {len(items):,}")
    with open(out / "interactions.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "parent_asin", "rating", "timestamp"])
        for u, h in final.items():
            w.writerows([u, *r] for r in h)
    with open(out / "items.jsonl", "w") as f:
        for i in sorted(items):
            f.write(json.dumps({"parent_asin": i, **meta[i]}) + "\n")

    # 3. images
    def fetch(i: str) -> bool:
        dest = out / "img" / f"{i}.jpg"
        if dest.exists():
            return True
        try:
            with urllib.request.urlopen(meta[i]["image"], timeout=20) as r:
                dest.write_bytes(r.read())
            return True
        except Exception:
            return False

    with ThreadPoolExecutor(32) as ex:
        ok = sum(ex.map(fetch, sorted(items)))
    print(f"images downloaded: {ok:,}/{len(items):,}")


if __name__ == "__main__":
    sys.exit(main())
