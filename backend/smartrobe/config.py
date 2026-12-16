"""Runtime configuration, read from environment variables prefixed with ``SMARTROBE_``."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SMARTROBE_", env_file=".env", extra="ignore")

    # Storage
    database_url: str = f"sqlite:///{BACKEND_DIR / 'var' / 'smartrobe.db'}"
    media_dir: Path = BACKEND_DIR / "var" / "media"

    # ML backends.
    #   embedder:  "clip" (CLIP ViT-B/32, needs torch + transformers), "simple"
    #              (colour-histogram features, no deep learning; for tests / tiny machines)
    #              or "auto" (clip if importable, else simple).
    embedder: Literal["auto", "clip", "simple"] = "auto"
    clip_model: str = "openai/clip-vit-base-patch32"

    #   segmenter: "sam" (Segment Anything via transformers), "grabcut" (OpenCV, CPU, no weights),
    #              "none" (keep the photo as is) or "auto" (grabcut).
    segmenter: Literal["auto", "sam", "grabcut", "none"] = "auto"
    sam_model: str = "facebook/sam-vit-base"

    #   tryon:     "overlay" (fast composite preview, CPU), "diffusion" (Stable Diffusion inpainting
    #              conditioned on the outfit, GPU recommended) or "idm_vton" (hosted IDM-VTON Space).
    tryon: Literal["overlay", "diffusion", "idm_vton"] = "overlay"
    diffusion_model: str = "stabilityai/stable-diffusion-2-inpainting"
    diffusion_steps: int = 30
    idm_vton_space: str = "yisol/IDM-VTON"

    # CORS origins for the web app (comma separated)
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


@lru_cache
def get_settings() -> Settings:
    return Settings()
