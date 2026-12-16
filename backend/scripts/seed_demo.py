"""Create a demo user from the photos in ../demo, run the style test and print suggestions.

    cd backend && python -m scripts.seed_demo            # uses SMARTROBE_* settings
    python -m scripts.seed_demo --tryon                  # also renders a try-on preview

Prints the user id and a link (http://localhost:8000/?profile=<id>) that opens this profile in the web app.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from smartrobe import services
from smartrobe.db import TryOnJob, User, init_db, session_factory
from smartrobe.schemas import QuizAnswers

DEMO = Path(__file__).resolve().parents[2] / "demo"

# Demo photos and a pair of sneakers drawn on the fly, so outfits are complete.
ITEMS = {
    "item-1.jpg": ("top", "Graphic tee", 25),
    "item-2.jpg": ("bottom", "Wide-leg jeans", 60),
    "item-3.jpg": ("bottom", "Cream joggers", 45),
    "item-4.jpg": ("outerwear", "Track jacket", 80),
    "item-5.jpg": ("top", "Smocked cami", 30),
    "item-6.jpg": ("bottom", "Distressed jeans", 70),
    "item-7.jpg": ("top", "Jersey tee", 35),
    "item-8.jpg": ("bottom", "Midi skirt", 55),
    "item-9.jpg": ("top", "Cropped hoodie", 50),
}


def sneakers_png() -> bytes:
    import io

    from PIL import Image, ImageDraw

    im = Image.new("RGB", (480, 300), "white")
    d = ImageDraw.Draw(im)
    for x in (30, 250):
        d.rounded_rectangle([x, 110, x + 200, 200], 40, fill=(245, 245, 245), outline=(60, 60, 60), width=6)
        d.rectangle([x, 190, x + 200, 215], fill=(40, 40, 40))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="Demo")
    ap.add_argument("--tryon", action="store_true")
    ap.add_argument("--occasion", default="casual")
    ap.add_argument("--temp", type=float, default=14)
    args = ap.parse_args()

    init_db()
    with session_factory()() as db:
        user = User(name=args.name)
        db.add(user)
        db.commit()
        services.save_quiz(db, user, QuizAnswers(
            styles=["streetwear", "sporty", "minimalist"], colors=["black", "white"], occasions=["casual"],
            description="comfortable oversized pieces with sneakers",
        ))
        print(f"user {user.id}  archetype: {user.archetype}")
        for fname, (cat, name, price) in ITEMS.items():
            t = time.time()
            item = services.add_item(db, user, (DEMO / fname).read_bytes(), None, name, price)
            guess = (item.auto_tags or {}).get("category_guess")
            if item.category != cat:  # keep the demo deterministic even if zero-shot guesses differently
                item.category = cat
                db.commit()
            print(f"  {name:18s} auto={guess or '-':9s} -> {cat:9s} {item.color:10s} "
                  f"formality={item.formality} warmth={item.warmth} {item.styles} ({time.time() - t:.1f}s)")
        services.add_item(db, user, sneakers_png(), "shoes", "White sneakers", 90)
        db.refresh(user)

        print(f"\nOutfits for {args.occasion}, {args.temp}°C:")
        results = services.recommend(db, user, args.occasion, args.temp, False, 3)
        for o, items in results:
            print(f"  {o.score:.2f}  " + " + ".join(i.name for i in items))
            for r in o.reasons:
                print(f"         - {r}")

        if args.tryon and results:
            photo = (DEMO / "user-photo.jpg").read_bytes()
            job = services.create_tryon_job(db, user, photo, [i.id for i in results[0][1]], "overlay")
            services.run_tryon_job(job.id)
            db.expire_all()
            job = db.get(TryOnJob, job.id)
            print(f"\nTry-on {job.status}: media/{job.result_path or job.error}")
        print(f"\nOpen http://localhost:8000/?profile={user.id}")


if __name__ == "__main__":
    sys.exit(main())
