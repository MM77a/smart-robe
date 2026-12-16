"""HTTP routes. All JSON endpoints live under /api; files are served from /media."""
from __future__ import annotations

import json
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import services
from .config import get_settings
from .db import Inspiration, Item, TryOnJob, User, get_db
from .ml.embedder import get_embedder
from .ml.recommender import OCCASIONS
from .ml.segment import get_segmenter
from .ml.tagging import PALETTE
from .ml.taste import ARCHETYPES, QUIZ
from .schemas import (EventIn, Insights, InspirationOut, ItemOut, ItemUpdate, Occasion, OutfitOut, QuizAnswers, TryOnJobOut,
                      UserCreate, UserOut)

router = APIRouter(prefix="/api")
_tryon_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tryon")
MAX_UPLOAD = 15 * 1024 * 1024

DB = Annotated[Session, Depends(get_db)]


def _user(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    return user


def _item(db: Session, item_id: str) -> Item:
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    return item


async def _read(upload: UploadFile) -> bytes:
    data = await upload.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Image too large (max 15 MB)")
    return data


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {"status": "ok", "embedder": get_embedder().name, "segmenter": get_segmenter().name, "tryon": s.tryon}


@router.get("/meta")
def meta() -> dict:
    """Everything the web app needs to render the style test and pickers."""
    return {
        "quiz": QUIZ,
        "colors": {k: list(v) for k, v in PALETTE.items()},
        "occasions": {k: v[1] for k, v in OCCASIONS.items()},
        "archetypes": ARCHETYPES,
        "categories": ["top", "bottom", "dress", "outerwear", "shoes"],
    }


# ── users ────────────────────────────────────────────────────────────────────

@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: DB) -> UserOut:
    user = User(name=body.name.strip())
    db.add(user)
    db.commit()
    return services.user_out(user)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: str, db: DB) -> UserOut:
    return services.user_out(_user(db, user_id))


@router.put("/users/{user_id}/quiz", response_model=UserOut)
def submit_quiz(user_id: str, body: QuizAnswers, db: DB) -> UserOut:
    unknown = set(body.styles) - set(QUIZ["styles"]["options"])
    if unknown:
        raise HTTPException(422, f"Unknown styles: {sorted(unknown)}")
    return services.user_out(services.save_quiz(db, _user(db, user_id), body))


# ── wardrobe ─────────────────────────────────────────────────────────────────

@router.get("/users/{user_id}/items", response_model=list[ItemOut])
def list_items(user_id: str, db: DB) -> list[ItemOut]:
    user = _user(db, user_id)
    return [services.item_out(i) for i in sorted(user.items, key=lambda i: i.created_at, reverse=True)]


@router.post("/users/{user_id}/items", response_model=ItemOut, status_code=201)
async def upload_item(
    user_id: str,
    db: DB,
    file: Annotated[UploadFile, File()],
    category: Annotated[str | None, Form()] = None,
    name: Annotated[str | None, Form()] = None,
    price: Annotated[float | None, Form()] = None,
) -> ItemOut:
    user = _user(db, user_id)
    if category and category not in ("top", "bottom", "dress", "outerwear", "shoes"):
        raise HTTPException(422, "Unknown category")
    data = await _read(file)
    try:
        item = services.add_item(db, user, data, category or None, name, price)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return services.item_out(item)


@router.patch("/items/{item_id}", response_model=ItemOut)
def update_item(item_id: str, body: ItemUpdate, db: DB) -> ItemOut:
    item = _item(db, item_id)
    changes = body.model_dump(exclude_unset=True)
    if "color" in changes and changes["color"] not in PALETTE:
        raise HTTPException(422, "Unknown colour")
    for k, v in changes.items():
        setattr(item, k, v)
    db.commit()
    return services.item_out(item)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: str, db: DB) -> None:
    services.delete_item(db, _item(db, item_id))


# ── outfits & feedback ───────────────────────────────────────────────────────

@router.get("/users/{user_id}/outfits", response_model=list[OutfitOut])
def outfits(
    user_id: str,
    db: DB,
    occasion: Occasion = "casual",
    temp_c: float | None = Query(None, ge=-40, le=55),
    rain: bool = False,
    k: int = Query(3, ge=1, le=10),
) -> list[OutfitOut]:
    user = _user(db, user_id)
    result = services.recommend(db, user, occasion, temp_c, rain, k)
    return [
        OutfitOut(items=[services.item_out(i) for i in items], score=o.score, breakdown=o.breakdown, reasons=o.reasons)
        for o, items in result
    ]


@router.post("/users/{user_id}/events", status_code=201)
def add_event(user_id: str, body: EventIn, db: DB) -> dict:
    try:
        ev = services.record_event(db, _user(db, user_id), body.kind, body.item_ids, body.context)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"id": ev.id}


@router.get("/users/{user_id}/insights", response_model=Insights)
def insights(user_id: str, db: DB) -> Insights:
    return services.insights(_user(db, user_id))


# ── try-on ───────────────────────────────────────────────────────────────────

@router.get("/users/{user_id}/inspirations", response_model=list[InspirationOut])
def list_inspirations(user_id: str, db: DB) -> list[InspirationOut]:
    _user(db, user_id)
    xs = db.scalars(select(Inspiration).where(Inspiration.user_id == user_id)
                    .order_by(Inspiration.created_at.desc()))
    return [services.inspiration_out(x) for x in xs]


@router.post("/users/{user_id}/inspirations", response_model=InspirationOut, status_code=201)
async def upload_inspiration(
    user_id: str,
    db: DB,
    file: Annotated[UploadFile, File()],
    source: Annotated[str, Form()] = "liked",
    note: Annotated[str | None, Form()] = None,
    taken_at: Annotated[datetime | None, Form()] = None,
) -> InspirationOut:
    user = _user(db, user_id)
    if source not in services.INSPIRATION_SOURCES:
        raise HTTPException(422, f"source must be one of {', '.join(services.INSPIRATION_SOURCES)}")
    data = await _read(file)
    try:
        x = services.add_inspiration(db, user, data, source, note, taken_at)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return services.inspiration_out(x)


@router.delete("/inspirations/{inspiration_id}", status_code=204)
def delete_inspiration(inspiration_id: str, db: DB) -> None:
    x = db.get(Inspiration, inspiration_id)
    if x is None:
        raise HTTPException(404, "Inspiration not found")
    services.delete_inspiration(db, x)


@router.get("/deck")
def taste_deck() -> list[dict]:
    """Images to swipe through when a new person starts (served from SMARTROBE_DECK_DIR)."""
    return [{k: v for k, v in c.items() if k != "rel"} for c in services.deck()]


@router.post("/users/{user_id}/deck/{card_id}", response_model=InspirationOut, status_code=201)
def like_deck_card(user_id: str, card_id: str, db: DB) -> InspirationOut:
    user = _user(db, user_id)
    try:
        return services.inspiration_out(services.like_card(db, user, card_id))
    except KeyError as exc:
        raise HTTPException(404, "Card not found") from exc


@router.get("/users/{user_id}/style-dna")
def style_dna_profile(user_id: str, db: DB) -> dict:
    """Weighted style mix, five dimensions, facets and trend, for everything the person has shown us,
    split into what they want (liked / saved) and what they own (closet, purchases, worn)."""
    return services.style_profile(db, _user(db, user_id))


@router.post("/users/{user_id}/tryon", response_model=TryOnJobOut, status_code=202)
async def start_tryon(
    user_id: str,
    db: DB,
    photo: Annotated[UploadFile, File()],
    item_ids: Annotated[str, Form(description="JSON list of item ids")],
    provider: Annotated[str | None, Form()] = None,
) -> TryOnJobOut:
    user = _user(db, user_id)
    try:
        ids = json.loads(item_ids)
        assert isinstance(ids, list)
    except Exception as exc:
        raise HTTPException(422, "item_ids must be a JSON list") from exc
    provider = provider or get_settings().tryon
    if provider not in ("overlay", "diffusion_fast", "diffusion", "idm_vton"):
        raise HTTPException(422, "Unknown provider")
    data = await _read(photo)
    try:
        job = services.create_tryon_job(db, user, data, [str(i) for i in ids], provider)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    _tryon_pool.submit(services.run_tryon_job, job.id)
    return services.job_out(job)


@router.get("/tryon/{job_id}", response_model=TryOnJobOut)
def tryon_status(job_id: str, db: DB) -> TryOnJobOut:
    job = db.get(TryOnJob, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return services.job_out(job)
