"""Database models and session handling (SQLite by default, any SQLAlchemy URL works)."""
from __future__ import annotations

import uuid
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, String, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from .config import get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return uuid.uuid4().hex


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    # Style test answers, the profile vector derived from them, and the nearest style archetype.
    quiz: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    quiz_vector: Mapped[list | None] = mapped_column(JSON, nullable=True)
    archetype: Mapped[str | None] = mapped_column(String(40), nullable=True)

    items: Mapped[list[Item]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Item(Base):
    __tablename__ = "items"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    category: Mapped[str] = mapped_column(String(20))  # top | bottom | dress | outerwear | shoes
    color: Mapped[str] = mapped_column(String(20), default="unknown")
    color_rgb: Mapped[list | None] = mapped_column(JSON, nullable=True)
    formality: Mapped[int] = mapped_column(Integer, default=2)  # 1 casual .. 3 formal
    warmth: Mapped[int] = mapped_column(Integer, default=2)  # 1 light .. 3 warm
    styles: Mapped[list] = mapped_column(JSON, default=list)
    auto_tags: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # model confidences
    image_path: Mapped[str] = mapped_column(String(255))
    cutout_path: Mapped[str] = mapped_column(String(255))
    embedding: Mapped[list | None] = mapped_column(JSON, nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    wear_count: Mapped[int] = mapped_column(Integer, default=0)
    last_worn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    user: Mapped[User] = relationship(back_populates="items")


class Event(Base):
    """An interaction with an outfit: like, dislike, wear or skip. Drives taste learning."""

    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    item_ids: Mapped[list] = mapped_column(JSON)
    context: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Inspiration(Base):
    """An image that tells us about taste without being in the closet: something the person
    liked, saved, bought or wore (a past purchase, a screenshot, a street-style photo)."""

    __tablename__ = "inspirations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(12), default="liked")  # liked|saved|purchased|worn
    note: Mapped[str] = mapped_column(String(200), default="")
    image_path: Mapped[str] = mapped_column(String(255))
    embedding: Mapped[list] = mapped_column(JSON)
    color: Mapped[str] = mapped_column(String(20), default="unknown")
    category: Mapped[str | None] = mapped_column(String(20), nullable=True)
    taken_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class TryOnJob(Base):
    __tablename__ = "tryon_jobs"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    item_ids: Mapped[list] = mapped_column(JSON)
    photo_path: Mapped[str] = mapped_column(String(255))
    provider: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(12), default="queued")  # queued|running|done|failed
    result_path: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


_engine = None
_SessionLocal: sessionmaker[Session] | None = None


def init_db(url: str | None = None) -> None:
    """Create the engine and tables. Called at app start-up (and by tests with their own URL)."""
    global _engine, _SessionLocal
    url = url or get_settings().database_url
    if url.startswith("sqlite:///"):
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    _engine = create_engine(url, connect_args=connect_args)
    _SessionLocal = sessionmaker(_engine, expire_on_commit=False)
    Base.metadata.create_all(_engine)


def session_factory() -> sessionmaker[Session]:
    if _SessionLocal is None:
        init_db()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db() -> Iterator[Session]:
    with session_factory()() as db:
        yield db
