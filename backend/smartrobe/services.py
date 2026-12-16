"""Application logic that ties the database to the three ML layers."""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

import numpy as np
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import storage
from .db import Event, Inspiration, Item, TryOnJob, User, session_factory, utcnow
from .ml import recommender as rec
from .ml import style_dna, taste
from .ml.embedder import get_embedder
from .ml.segment import cutout, get_segmenter
from .ml.tagging import auto_tags
from .ml.tryon import GarmentInput, get_provider
from .schemas import Insights, InspirationOut, ItemOut, QuizAnswers, TryOnJobOut, UserOut

log = logging.getLogger(__name__)


# ── serialisation ────────────────────────────────────────────────────────────

def user_out(u: User) -> UserOut:
    return UserOut(id=u.id, name=u.name, created_at=u.created_at,
                   quiz=QuizAnswers(**u.quiz) if u.quiz else None, archetype=u.archetype)


def item_out(i: Item) -> ItemOut:
    return ItemOut(
        id=i.id, name=i.name, category=i.category, color=i.color, color_rgb=i.color_rgb,
        formality=i.formality, warmth=i.warmth, styles=i.styles or [], auto_tags=i.auto_tags,
        image_url=storage.url_for(i.image_path), cutout_url=storage.url_for(i.cutout_path),
        price=i.price, wear_count=i.wear_count, last_worn_at=i.last_worn_at, created_at=i.created_at,
    )


def job_out(j: TryOnJob) -> TryOnJobOut:
    return TryOnJobOut(
        id=j.id, status=j.status, provider=j.provider, item_ids=j.item_ids,
        photo_url=storage.url_for(j.photo_path), result_url=storage.url_for(j.result_path),
        error=j.error, created_at=j.created_at, finished_at=j.finished_at,
    )


# ── style test ───────────────────────────────────────────────────────────────

def save_quiz(db: Session, user: User, answers: QuizAnswers) -> User:
    emb = get_embedder()
    vec = taste.quiz_vector(answers.model_dump(), emb)
    user.quiz = answers.model_dump()
    user.quiz_vector = vec.tolist()
    user.archetype = taste.nearest_archetype(vec, emb) if emb.multimodal else _archetype_from_words(answers)
    db.commit()
    return user


def _archetype_from_words(answers: QuizAnswers) -> str:
    """Without CLIP, map the first chosen style word to its archetype directly."""
    for name, desc in taste.ARCHETYPES.items():
        if answers.styles and answers.styles[0] in desc:
            return name
    return "Quiet Minimalist"


# ── wardrobe ─────────────────────────────────────────────────────────────────

def add_item(db: Session, user: User, data: bytes, category: str | None, name: str | None,
             price: float | None) -> Item:
    img = storage.load_upload(data)
    cut = cutout(img, get_segmenter())
    emb = get_embedder()
    vec = emb.embed_images([cut])[0]
    tags = auto_tags(cut, vec, emb)
    final_category = category or tags.category or "top"
    item = Item(
        user_id=user.id,
        name=name or _default_name(tags.color, (tags.confidence or {}).get("kind") or final_category),
        category=final_category,
        color=tags.color, color_rgb=tags.color_rgb,
        formality=tags.formality, warmth=tags.warmth, styles=tags.styles,
        auto_tags={**tags.confidence, "category_guess": tags.category} if tags.confidence else None,
        image_path=storage.save_image(img, f"items/{user.id}"),
        cutout_path=storage.save_image(cut, f"items/{user.id}", "_cut"),
        embedding=vec.tolist(), price=price,
    )
    db.add(item)
    db.commit()
    return item


def _default_name(color: str, kind: str) -> str:
    text = kind if color == "unknown" else f"{color} {kind}"
    return text[:1].upper() + text[1:]


def delete_item(db: Session, item: Item) -> None:
    storage.delete(item.image_path)
    storage.delete(item.cutout_path)
    db.delete(item)
    db.commit()


# ── recommendations ──────────────────────────────────────────────────────────

def _garment(i: Item) -> rec.Garment:
    return rec.Garment(
        id=i.id, category=i.category, color=i.color, formality=i.formality, warmth=i.warmth,
        vec=np.asarray(i.embedding, dtype=np.float32) if i.embedding else None,
        name=i.name, wear_count=i.wear_count, last_worn_at=i.last_worn_at,
    )


def build_profile(db: Session, user: User, items: dict[str, Item]) -> rec.Profile:
    emb = get_embedder()
    events = db.scalars(select(Event).where(Event.user_id == user.id).order_by(Event.created_at)).all()
    taste_events = []
    disliked: set[frozenset[str]] = set()
    for e in events:
        vecs = [items[i].embedding for i in e.item_ids if i in items and items[i].embedding]
        if vecs:
            taste_events.append(taste.TasteEvent(e.kind, np.asarray(vecs, dtype=np.float32), e.created_at))
        if e.kind == "dislike":
            disliked.add(frozenset(e.item_ids))
    quiz_vec = np.asarray(user.quiz_vector, dtype=np.float32) if user.quiz_vector and emb.multimodal else None
    # Liked / saved inspiration images say what the person wants to look like: blend them in.
    liked = db.scalars(select(Inspiration).where(Inspiration.user_id == user.id,
                                                 Inspiration.source.in_(style_dna.WANTED_SOURCES))).all()
    if liked and emb.multimodal:
        v = np.mean([np.asarray(x.embedding, np.float32) for x in liked], axis=0)
        v = v / max(float(np.linalg.norm(v)), 1e-8)
        quiz_vec = v if quiz_vec is None else (quiz_vec + v) / max(float(np.linalg.norm(quiz_vec + v)), 1e-8)
    return rec.Profile(
        quiz_vec=quiz_vec,
        learned_vec=taste.behaviour_vector(taste_events, emb.dim),
        liked_colors=set((user.quiz or {}).get("colors", [])),
        disliked_sets=disliked,
    )


def recommend(db: Session, user: User, occasion: str, temp_c: float | None, rain: bool, k: int):
    items = {i.id: i for i in user.items}
    profile = build_profile(db, user, items)
    emb = get_embedder()
    occ_vec = None
    if emb.multimodal:
        occ_vec = emb.embed_texts([rec.OCCASIONS.get(occasion, rec.OCCASIONS["casual"])[1]])[0]
    ctx = rec.Context(occasion=occasion, temp_c=temp_c, rain=rain, occasion_vec=occ_vec)
    outfits = rec.recommend([_garment(i) for i in items.values()], profile, ctx, top_k=k)
    return [(o, [items[i] for i in o.item_ids]) for o in outfits]


def record_event(db: Session, user: User, kind: str, item_ids: list[str], context: dict | None) -> Event:
    owned = {i.id: i for i in user.items}
    ids = [i for i in item_ids if i in owned]
    if not ids:
        raise ValueError("None of these items belong to the user")
    ev = Event(user_id=user.id, kind=kind, item_ids=ids, context=context)
    db.add(ev)
    if kind == "wear":
        now = utcnow()
        for i in ids:
            owned[i].wear_count += 1
            owned[i].last_worn_at = now
    db.commit()
    return ev


# ── sustainability insights ──────────────────────────────────────────────────

def insights(user: User) -> Insights:
    items = list(user.items)
    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)

    def worn_recently(i: Item) -> bool:
        if i.last_worn_at is None:
            return False
        t = i.last_worn_at if i.last_worn_at.tzinfo else i.last_worn_at.replace(tzinfo=timezone.utc)
        return t >= cutoff

    worn = sum(worn_recently(i) for i in items)
    by_cat: dict[str, int] = {}
    by_color: dict[str, int] = {}
    for i in items:
        by_cat[i.category] = by_cat.get(i.category, 0) + 1
        by_color[i.color] = by_color.get(i.color, 0) + 1
    priced = [i for i in items if i.price]
    cpw = None
    if priced:
        cpw = round(float(np.mean([i.price / max(i.wear_count, 1) for i in priced])), 2)
    c = by_cat
    shoes = max(c.get("shoes", 0), 1)
    possible = (c.get("top", 0) * c.get("bottom", 0) + c.get("dress", 0)) * shoes * (c.get("outerwear", 0) + 1)
    return Insights(
        total_items=len(items),
        worn_last_30_days=worn,
        utilization=round(worn / len(items), 3) if items else 0.0,
        never_worn=[item_out(i) for i in items if i.wear_count == 0][:12],
        most_worn=[item_out(i) for i in sorted(items, key=lambda i: -i.wear_count)[:5] if i.wear_count > 0],
        by_category=by_cat, by_color=by_color,
        possible_outfits=possible,
        total_wears=sum(i.wear_count for i in items),
        avg_cost_per_wear=cpw,
    )


# ── try-on ───────────────────────────────────────────────────────────────────

def describe(i: Item) -> str:
    kind = (i.auto_tags or {}).get("kind") or i.name or i.category
    return f"{i.color} {kind}".strip()


def create_tryon_job(db: Session, user: User, photo: bytes, item_ids: list[str], provider: str) -> TryOnJob:
    owned = {i.id for i in user.items}
    ids = [i for i in item_ids if i in owned]
    if not ids:
        raise ValueError("Pick at least one of your items")
    img = storage.load_upload(photo)
    job = TryOnJob(user_id=user.id, item_ids=ids, provider=provider,
                   photo_path=storage.save_image(img, f"tryon/{user.id}", "_person"))
    db.add(job)
    db.commit()
    return job


def run_tryon_job(job_id: str) -> None:
    """Executed in a worker thread; opens its own DB session."""
    with session_factory()() as db:
        job = db.get(TryOnJob, job_id)
        if job is None:
            return
        job.status = "running"
        db.commit()
        try:
            items = [db.get(Item, i) for i in job.item_ids]
            garments = [
                GarmentInput(i.category, Image.open(storage.abspath(i.cutout_path)).convert("RGBA"), describe(i))
                for i in items if i is not None
            ]
            person = Image.open(storage.abspath(job.photo_path)).convert("RGB")
            result = get_provider(job.provider).render(person, garments)
            job.result_path = storage.save_image(result, f"tryon/{job.user_id}", "_result")
            job.status = "done"
        except Exception as exc:
            log.exception("Try-on job %s failed", job_id)
            job.status = "failed"
            job.error = str(exc)[:500]
        job.finished_at = utcnow()
        db.commit()



# ── style DNA and wanted vs owned ────────────────────────────────────────────

INSPIRATION_SOURCES = ("liked", "saved", "purchased", "worn")


def _top_styles(probs: np.ndarray, k: int = 3) -> list[dict]:
    return [{"style": style_dna.STYLE_KEYS[i], "label": style_dna.STYLES[style_dna.STYLE_KEYS[i]][0],
             "label_zh": style_dna.STYLES[style_dna.STYLE_KEYS[i]][1], "share": round(float(probs[i]), 3)}
            for i in np.argsort(-probs)[:k]]


def inspiration_out(x: Inspiration) -> InspirationOut:
    probs = style_dna.get_classifier().predict_proba(np.asarray(x.embedding, np.float32))[0]
    return InspirationOut(id=x.id, source=x.source, note=x.note, image_url=storage.url_for(x.image_path),
                          color=x.color, category=x.category, taken_at=x.taken_at, created_at=x.created_at,
                          top_styles=_top_styles(probs))


def add_inspiration(db: Session, user: User, data: bytes, source: str, note: str | None,
                    taken_at: datetime | None, img: Image.Image | None = None) -> Inspiration:
    """Inspiration images are whole looks (often with a person), so they are not cut out."""
    img = img if img is not None else storage.load_upload(data)
    emb = get_embedder()
    vec = emb.embed_images([img])[0]
    tags = auto_tags(img, vec, emb)
    x = Inspiration(user_id=user.id, source=source, note=(note or "")[:200],
                    image_path=storage.save_image(img, f"inspiration/{user.id}"), embedding=vec.tolist(),
                    color=tags.color, category=tags.category, taken_at=taken_at)
    db.add(x)
    db.commit()
    return x


def delete_inspiration(db: Session, x: Inspiration) -> None:
    storage.delete(x.image_path)
    db.delete(x)
    db.commit()


def _samples(user: User, inspirations: list[Inspiration]) -> tuple[list, list]:
    clf = style_dna.get_classifier()
    wanted, owned = [], []
    rows = [(x.id, x.embedding, x.source, x.color, x.category, x.taken_at, x.image_path) for x in inspirations]
    rows += [(i.id, i.embedding, "worn" if i.wear_count else "owned", i.color, i.category,
              i.last_worn_at or i.created_at, i.cutout_path) for i in user.items if i.embedding]
    if not rows:
        return wanted, owned
    V = np.asarray([r[1] for r in rows], np.float32)
    P, D = clf.predict_proba(V), clf.dimensions(V)
    for r, v, p, d in zip(rows, V, P, D):
        sample = style_dna.Sample(id=r[0], vec=v, probs=p, source=r[2], color=r[3], category=r[4],
                                  taken_at=r[5], image_url=storage.url_for(r[6]), dims=d)
        (wanted if r[2] in style_dna.WANTED_SOURCES else owned).append(sample)
    return wanted, owned


def style_profile(db: Session, user: User) -> dict:
    xs = list(db.scalars(select(Inspiration).where(Inspiration.user_id == user.id)))
    wanted, owned = _samples(user, xs)
    clf = style_dna.get_classifier()
    return {
        "model": {"mode": clf.mode, **clf.meta},
        "overall": style_dna.analyze(wanted + owned),
        "wanted": style_dna.analyze(wanted),
        "owned": style_dna.analyze(owned),
        "compare": style_dna.compare(wanted, owned),
    }


# ── taste deck ───────────────────────────────────────────────────────────────

_deck_cache: list[dict] | None = None


def deck() -> list[dict]:
    """Cards for the swipe-to-like onboarding: every image in settings.deck_dir, cut out once."""
    global _deck_cache
    if _deck_cache is not None:
        return _deck_cache
    from .config import get_settings
    from .ml.tagging import dominant_color

    folder = get_settings().deck_dir
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp")
                   and not p.stem.startswith("user")) if folder.is_dir() else []
    cards = []
    for p in files:
        rel = f"deck/{p.stem}.png"
        dest = storage.abspath(rel)
        if not dest.exists():
            cut = cutout(Image.open(p).convert("RGB"), get_segmenter())
            dest.parent.mkdir(parents=True, exist_ok=True)
            cut.save(dest)
        _, rgb = dominant_color(Image.open(dest))
        cards.append({"id": p.stem, "image_url": storage.url_for(rel), "color_rgb": rgb, "rel": rel})
    _deck_cache = cards
    return cards


def like_card(db: Session, user: User, card_id: str) -> Inspiration:
    card = next((c for c in deck() if c["id"] == card_id), None)
    if card is None:
        raise KeyError(card_id)
    # keep the cut-out (transparent background) so it sits on a colour field like closet items
    img = Image.open(storage.abspath(card["rel"])).convert("RGBA")
    return add_inspiration(db, user, b"", "liked", f"deck:{card_id}", None, img=img)
