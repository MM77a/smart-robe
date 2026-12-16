"""Isolate the garment from a photo (proposal: "Your Photos → SAM → isolated clothes").

* ``SamSegmenter`` – Segment Anything (Kirillov et al., ICCV 2023) prompted with a box covering
  the central part of the photo, where people usually hold or lay the garment.
* ``GrabCutSegmenter`` – classic graph-cut segmentation (OpenCV), CPU-only, no model weights.
  Product photos on a plain background are handled by a fast border-colour check first.

Each segmenter returns a full-size boolean mask; ``cutout`` turns it into an RGBA image cropped
to the garment with a transparent background.
"""
from __future__ import annotations

import logging
import threading
from functools import lru_cache
from typing import Protocol

import numpy as np
from PIL import Image

from ..config import get_settings

log = logging.getLogger(__name__)


class Segmenter(Protocol):
    name: str

    def mask(self, img: Image.Image) -> np.ndarray: ...


def clean_mask(mask: np.ndarray) -> np.ndarray:
    """Keep the main object; a degenerate (near-empty or near-full) mask becomes all-foreground."""
    mask = mask.astype(bool)
    frac = mask.mean()
    if frac < 0.02 or frac > 0.97:
        return np.ones_like(mask)
    return _largest_component(mask)


def cutout(img: Image.Image, segmenter: Segmenter, pad: int = 8) -> Image.Image:
    mask = clean_mask(segmenter.mask(img))
    if mask.all():
        return img.convert("RGBA")
    ys, xs = np.nonzero(mask)
    y0, y1 = max(ys.min() - pad, 0), min(ys.max() + pad, mask.shape[0] - 1)
    x0, x1 = max(xs.min() - pad, 0), min(xs.max() + pad, mask.shape[1] - 1)
    rgba = np.dstack([np.asarray(img.convert("RGB")), (mask * 255).astype(np.uint8)])
    return Image.fromarray(rgba[y0 : y1 + 1, x0 : x1 + 1], "RGBA")


def _largest_component(mask: np.ndarray) -> np.ndarray:
    import cv2

    n, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    if n <= 2:
        return mask
    areas = stats[1:, cv2.CC_STAT_AREA]
    keep = 1 + np.flatnonzero(areas >= 0.15 * areas.max())  # main piece plus large parts (e.g. a shoe pair)
    return np.isin(labels, keep)


def _plain_background_mask(arr: np.ndarray) -> np.ndarray | None:
    """If the photo border is one flat colour (studio/product shot), mask everything that differs."""
    import cv2

    h, w = arr.shape[:2]
    b = max(2, min(h, w) // 50)
    border = np.concatenate([arr[:b].reshape(-1, 3), arr[-b:].reshape(-1, 3),
                             arr[:, :b].reshape(-1, 3), arr[:, -b:].reshape(-1, 3)]).astype(np.float32)
    if border.std(axis=0).max() > 12:
        return None
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(arr.astype(np.float32) - bg, axis=2)
    mask = (dist > 28).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
    # fill holes: anything not reachable from the border is foreground
    flood = mask.copy()
    ff = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(flood, ff, (0, 0), 1)
    return mask | (1 - flood)


class GrabCutSegmenter:
    name = "grabcut"

    def mask(self, img: Image.Image) -> np.ndarray:
        import cv2

        arr = np.asarray(img.convert("RGB"))
        plain = _plain_background_mask(arr)
        if plain is not None:
            return plain.astype(bool)
        # GrabCut on a reduced copy (it is O(pixels)), then upscale the mask.
        scale = 400 / max(arr.shape[:2])
        small = cv2.resize(arr, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) if scale < 1 else arr
        h, w = small.shape[:2]
        rect = (int(w * 0.06), int(h * 0.04), int(w * 0.88), int(h * 0.92))
        mask = np.zeros((h, w), np.uint8)
        bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(cv2.cvtColor(small, cv2.COLOR_RGB2BGR), mask, rect, bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)
        fg = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
        if small is not arr:
            fg = cv2.resize(fg, (arr.shape[1], arr.shape[0]), interpolation=cv2.INTER_NEAREST)
        return fg.astype(bool)


class SamSegmenter:
    name = "sam"

    def __init__(self, model_name: str) -> None:
        import torch
        from transformers import SamModel, SamProcessor

        self._torch = torch
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model = SamModel.from_pretrained(model_name).to(self.device).eval()
        self.processor = SamProcessor.from_pretrained(model_name)
        self._lock = threading.Lock()

    def mask(self, img: Image.Image) -> np.ndarray:
        rgb = img.convert("RGB")
        arr = np.asarray(rgb)
        plain = _plain_background_mask(arr)
        if plain is not None:
            return plain.astype(bool)
        w, h = rgb.size
        box = [[[w * 0.06, h * 0.04, w * 0.94, h * 0.96]]]
        with self._lock, self._torch.no_grad():
            inputs = self.processor(rgb, input_boxes=box, return_tensors="pt").to(self.device)
            out = self.model(**inputs)
            masks = self.processor.image_processor.post_process_masks(
                out.pred_masks.cpu(), inputs["original_sizes"].cpu(), inputs["reshaped_input_sizes"].cpu()
            )[0][0]  # (3 candidate masks, H, W)
        best = int(out.iou_scores[0, 0].argmax())
        return masks[best].numpy().astype(bool)


class NoSegmenter:
    name = "none"

    def mask(self, img: Image.Image) -> np.ndarray:
        return np.ones((img.size[1], img.size[0]), bool)


_lock = threading.Lock()


@lru_cache
def _build(kind: str, model: str) -> Segmenter:
    if kind == "sam":
        return SamSegmenter(model)
    if kind == "none":
        return NoSegmenter()
    try:
        import cv2  # noqa: F401
    except ImportError:
        log.warning("OpenCV missing; garments will not be cut out")
        return NoSegmenter()
    return GrabCutSegmenter()


def get_segmenter() -> Segmenter:
    s = get_settings()
    with _lock:
        return _build(s.segmenter, s.sam_model)
