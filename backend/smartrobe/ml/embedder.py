"""Layer 1 – Understand style: map garment images and style words into one vector space.

``ClipEmbedder`` uses CLIP (Radford et al., ICML 2021), trained with the InfoNCE contrastive
objective, so an image of a garment and the words "minimalist office look" can be compared with
cosine similarity. ``SimpleEmbedder`` is a dependency-free stand-in (colour/texture histograms)
used for tests and machines without PyTorch; it cannot relate text to images in a meaningful way.
"""
from __future__ import annotations

import hashlib
import logging
import threading
from functools import lru_cache
from typing import Protocol

import numpy as np
from PIL import Image

from ..config import get_settings

log = logging.getLogger(__name__)


def l2norm(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.maximum(n, 1e-8)


class Embedder(Protocol):
    name: str
    dim: int
    #: True when image and text vectors share a meaningful space (zero-shot tagging works).
    multimodal: bool

    def embed_images(self, images: list[Image.Image]) -> np.ndarray: ...

    def embed_texts(self, texts: list[str]) -> np.ndarray: ...


class ClipEmbedder:
    name = "clip"
    multimodal = True

    def __init__(self, model_name: str) -> None:
        import torch
        from transformers import CLIPModel, CLIPProcessor

        self._torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        log.info("Loading %s on %s", model_name, self.device)
        self.model = CLIPModel.from_pretrained(model_name).to(self.device).eval()
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.dim = int(self.model.config.projection_dim)
        self._lock = threading.Lock()
        self._text_cache: dict[str, np.ndarray] = {}

    @staticmethod
    def _as_tensor(out):
        # Newer transformers versions may return a model output object instead of a tensor.
        return out if hasattr(out, "norm") else out.pooler_output

    def embed_images(self, images: list[Image.Image]) -> np.ndarray:
        rgb = [_on_white(im) for im in images]
        with self._lock, self._torch.no_grad():
            inputs = self.processor(images=rgb, return_tensors="pt").to(self.device)
            feats = self._as_tensor(self.model.get_image_features(**inputs))
        return l2norm(feats.cpu().numpy().astype(np.float32))

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        missing = [t for t in dict.fromkeys(texts) if t not in self._text_cache]
        if missing:
            with self._lock, self._torch.no_grad():
                inputs = self.processor(text=missing, return_tensors="pt", padding=True).to(self.device)
                feats = self._as_tensor(self.model.get_text_features(**inputs))
            for t, f in zip(missing, l2norm(feats.cpu().numpy().astype(np.float32))):
                self._text_cache[t] = f
        return np.stack([self._text_cache[t] for t in texts])


class SimpleEmbedder:
    """HSV colour histogram + coarse grey-level layout. Fast and deterministic; no semantics."""

    name = "simple"
    multimodal = False
    dim = 8 * 4 * 4 + 64

    def embed_images(self, images: list[Image.Image]) -> np.ndarray:
        out = []
        for im in images:
            rgba = im.convert("RGBA")
            alpha = np.asarray(rgba)[..., 3].reshape(-1) > 0
            hsv = np.asarray(rgba.convert("RGB").convert("HSV")).reshape(-1, 3)
            if alpha.any():
                hsv = hsv[alpha]
            hist, _ = np.histogramdd(hsv, bins=(8, 4, 4), range=((0, 256),) * 3)
            hist = hist.reshape(-1) / max(len(hsv), 1)
            layout = np.asarray(_on_white(im).convert("L").resize((8, 8)), dtype=np.float32).reshape(-1) / 255
            out.append(np.concatenate([hist * 4, layout - layout.mean()]))
        return l2norm(np.asarray(out, dtype=np.float32))

    def embed_texts(self, texts: list[str]) -> np.ndarray:
        out = []
        for t in texts:
            seed = int.from_bytes(hashlib.sha256(t.lower().encode()).digest()[:8], "little")
            out.append(np.random.default_rng(seed).standard_normal(self.dim))
        return l2norm(np.asarray(out, dtype=np.float32))


def _on_white(im: Image.Image) -> Image.Image:
    """Flatten a transparent cut-out onto white, which is how product photos usually look."""
    if im.mode != "RGBA":
        return im.convert("RGB")
    bg = Image.new("RGB", im.size, (255, 255, 255))
    bg.paste(im, mask=im.split()[3])
    return bg


_lock = threading.Lock()


@lru_cache
def _build(kind: str, model: str) -> Embedder:
    if kind in ("auto", "clip"):
        try:
            return ClipEmbedder(model)
        except Exception as exc:  # ImportError, missing weights, no network…
            if kind == "clip":
                raise
            log.warning("CLIP unavailable (%s); falling back to SimpleEmbedder", exc)
    return SimpleEmbedder()


def get_embedder() -> Embedder:
    s = get_settings()
    with _lock:
        return _build(s.embedder, s.clip_model)
