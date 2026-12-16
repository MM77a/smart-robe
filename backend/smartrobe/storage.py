"""Local file storage for uploaded photos, cut-outs and try-on results.

Paths stored in the database are relative to ``media_dir`` and served under ``/media``.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageOps

from .config import get_settings
from .db import new_id

MAX_SIDE = 1024  # uploads are downscaled to keep inference fast


def media_root() -> Path:
    root = Path(get_settings().media_dir)
    root.mkdir(parents=True, exist_ok=True)
    return root


def abspath(rel: str) -> Path:
    return media_root() / rel


def url_for(rel: str | None) -> str | None:
    return f"/media/{rel}" if rel else None


def load_upload(data: bytes) -> Image.Image:
    """Decode an uploaded image, honour EXIF rotation and downscale it."""
    try:
        img = Image.open(io.BytesIO(data))
        img = ImageOps.exif_transpose(img)
    except Exception as exc:  # PIL raises several types for bad input
        raise ValueError("Not a readable image") from exc
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    return img


def save_image(img: Image.Image, folder: str, suffix: str = "") -> str:
    """Save as PNG when the image has transparency, JPEG otherwise. Returns the relative path."""
    ext = "png" if img.mode == "RGBA" else "jpg"
    rel = f"{folder}/{new_id()}{suffix}.{ext}"
    dest = abspath(rel)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if ext == "jpg":
        img.convert("RGB").save(dest, quality=90)
    else:
        img.save(dest)
    return rel


def delete(rel: str | None) -> None:
    if rel:
        abspath(rel).unlink(missing_ok=True)
