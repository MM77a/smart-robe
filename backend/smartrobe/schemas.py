from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["top", "bottom", "dress", "outerwear", "shoes"]
Occasion = Literal["casual", "work", "formal", "date", "sport"]
EventKind = Literal["like", "dislike", "wear", "skip"]


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)


class QuizAnswers(BaseModel):
    styles: list[str] = Field(default_factory=list, max_length=3)
    colors: list[str] = Field(default_factory=list, max_length=5)
    occasions: list[Occasion] = Field(default_factory=list, max_length=5)
    description: str = Field(default="", max_length=200)


class UserOut(BaseModel):
    id: str
    name: str
    created_at: datetime
    quiz: QuizAnswers | None
    archetype: str | None


class ItemOut(BaseModel):
    id: str
    name: str
    category: Category
    color: str
    color_rgb: list[int] | None
    formality: int
    warmth: int
    styles: list[str]
    auto_tags: dict | None
    image_url: str
    cutout_url: str
    price: float | None
    wear_count: int
    last_worn_at: datetime | None
    created_at: datetime


class ItemUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    category: Category | None = None
    color: str | None = None
    formality: int | None = Field(default=None, ge=1, le=3)
    warmth: int | None = Field(default=None, ge=1, le=3)
    price: float | None = Field(default=None, ge=0)


class OutfitOut(BaseModel):
    items: list[ItemOut]
    score: float
    breakdown: dict[str, float]
    reasons: list[str]


class EventIn(BaseModel):
    kind: EventKind
    item_ids: list[str] = Field(min_length=1, max_length=6)
    context: dict | None = None


class TryOnJobOut(BaseModel):
    id: str
    status: Literal["queued", "running", "done", "failed"]
    provider: str
    item_ids: list[str]
    photo_url: str
    result_url: str | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class Insights(BaseModel):
    total_items: int
    worn_last_30_days: int
    utilization: float  # share of the wardrobe worn in the last 30 days
    never_worn: list[ItemOut]
    most_worn: list[ItemOut]
    by_category: dict[str, int]
    by_color: dict[str, int]
    possible_outfits: int
    total_wears: int
    avg_cost_per_wear: float | None


class InspirationOut(BaseModel):
    id: str
    source: str
    note: str
    image_url: str | None
    color: str
    category: str | None
    taken_at: datetime | None
    created_at: datetime
    top_styles: list[dict] = Field(default_factory=list)
