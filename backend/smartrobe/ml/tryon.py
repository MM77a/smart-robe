"""Layer 3 – Show the result: put a recommended outfit on the user's photo.

Three interchangeable providers (``SMARTROBE_TRYON``):

* ``overlay``   – instant preview on CPU. A Keypoint R-CNN skeleton locates shoulders, hips
                  and ankles (falling back to silhouette proportions); garment cut-outs are
                  scaled into those body regions and alpha-composited.
                  Good for layout and colour; it does not model draping. Always available.
* ``diffusion`` – conditional latent diffusion (Stable Diffusion inpainting). The overlay
                  composite is the starting point and the clothing regions are re-generated,
                  conditioned on a text description built from the garments' tags, so the result
                  keeps the outfit's colours and layout but looks photographic. GPU recommended.
* ``idm_vton``  – calls a hosted IDM-VTON Space (garment-specific diffusion try-on) through
                  ``gradio_client``; upper-body garment only. Needs internet access to *.hf.space.
"""
from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from functools import lru_cache
from typing import Protocol

import numpy as np
from PIL import Image, ImageFilter

from ..config import get_settings

log = logging.getLogger(__name__)


@dataclass
class GarmentInput:
    category: str
    cutout: Image.Image  # RGBA
    description: str      # e.g. "navy blazer"


class TryOnProvider(Protocol):
    name: str

    def render(self, person: Image.Image, garments: list[GarmentInput]) -> Image.Image: ...


# Body bands as fractions of the person's height (top of head = 0, feet = 1).
REGIONS = {
    "top": (0.17, 0.52, 1.00),
    "outerwear": (0.15, 0.58, 1.12),
    "dress": (0.17, 0.82, 1.00),
    "bottom": (0.47, 0.90, 0.85),
    "shoes": (0.90, 1.00, 0.80),
}
PAINT_ORDER = ("bottom", "shoes", "dress", "top", "outerwear")


class PoseEstimator:
    """Keypoint R-CNN (COCO keypoints): shoulders, hips, knees and ankles of the main person.

    Garments are placed relative to the skeleton, so half-body photos and busy scenes work.
    Weights come from torchvision (download.pytorch.org) on first use.
    """

    def __init__(self) -> None:
        import torch
        from torchvision.models.detection import KeypointRCNN_ResNet50_FPN_Weights, keypointrcnn_resnet50_fpn

        self._torch = torch
        weights = KeypointRCNN_ResNet50_FPN_Weights.DEFAULT
        self.model = keypointrcnn_resnet50_fpn(weights=weights).eval()
        self.transform = weights.transforms()
        self._lock = threading.Lock()

    def keypoints(self, img: Image.Image) -> dict[str, tuple[float, float] | None] | None:
        from torchvision.transforms.functional import pil_to_tensor

        small = img.convert("RGB")
        small.thumbnail((800, 800))
        scale = img.size[0] / small.size[0]
        with self._lock, self._torch.no_grad():
            out = self.model([self.transform(pil_to_tensor(small))])[0]
        ok = out["scores"] > 0.7
        if not ok.any():
            return None
        boxes = out["boxes"][ok].numpy()
        area = (boxes[:, 2] - boxes[:, 0]) * (boxes[:, 3] - boxes[:, 1])
        i = int(np.argmax(out["scores"][ok].numpy() * area))
        kp = out["keypoints"][ok][i].numpy() * scale
        vis = out["keypoints_scores"][ok][i].numpy()
        names = {"ls": 5, "rs": 6, "lh": 11, "rh": 12, "lk": 13, "rk": 14, "la": 15, "ra": 16}
        return {n: (float(kp[j, 0]), float(kp[j, 1])) if vis[j] > 1.0 else None for n, j in names.items()}


@lru_cache
def _pose_estimator() -> PoseEstimator | None:
    try:
        return PoseEstimator()
    except Exception as exc:  # torch/torchvision missing or weights unavailable
        log.warning("Pose estimator unavailable (%s); using silhouette proportions", exc)
        return None


def _mid(a, b):
    if a and b:
        return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    return a or b


def pose_boxes(kp: dict) -> dict[str, tuple[int, int, int, int]] | None:
    sh = _mid(kp["ls"], kp["rs"])
    if sh is None or kp["ls"] is None or kp["rs"] is None:
        return None
    sw = abs(kp["ls"][0] - kp["rs"][0])
    if sw < 10:
        return None
    hip = _mid(kp["lh"], kp["rh"]) or (sh[0], sh[1] + 1.55 * sw)
    torso = max(hip[1] - sh[1], 0.8 * sw)
    knee = _mid(kp["lk"], kp["rk"])
    ankle = _mid(kp["la"], kp["ra"])
    if ankle is None:
        ankle = (hip[0], (knee[1] + 1.0 * (knee[1] - hip[1])) if knee else hip[1] + 1.55 * torso)
    leg = ankle[1] - hip[1]
    cx, hx = sh[0], hip[0]

    def box(x, w, y0, y1):
        return (int(x - w / 2), int(y0), int(x + w / 2), int(y1))

    return {
        "top": box(cx, sw * 1.55, sh[1] - 0.12 * torso, hip[1] + 0.12 * torso),
        "outerwear": box(cx, sw * 1.75, sh[1] - 0.16 * torso, hip[1] + 0.3 * torso),
        "dress": box(cx, sw * 1.6, sh[1] - 0.1 * torso, hip[1] + 0.85 * leg),
        "bottom": box(hx, sw * 1.15, hip[1] - 0.1 * torso, ankle[1] + 0.02 * leg),
        "shoes": box(ankle[0], sw * 1.1, ankle[1] - 0.06 * leg, ankle[1] + 0.12 * leg),
    }


def person_mask(person: Image.Image) -> np.ndarray:
    from .segment import clean_mask, get_segmenter

    mask = clean_mask(get_segmenter().mask(person))
    if mask.all() or mask.mean() < 0.01:  # nothing usable: assume a centred, full-height subject
        h, w = mask.shape
        mask = np.zeros((h, w), bool)
        mask[int(h * 0.03):, int(w * 0.2):int(w * 0.8)] = True
    return mask


def region_boxes(mask: np.ndarray) -> dict[str, tuple[int, int, int, int]]:
    """Garment regions from standard body proportions of the silhouette's bounding box
    (head ~13% of height, shoulders ~17%, hips ~50%, ankles ~95%)."""
    ys, xs = np.nonzero(mask)
    y0, y1, x0, x1 = ys.min(), ys.max(), xs.min(), xs.max()
    h, cx = y1 - y0, (x0 + x1) / 2
    w = min(x1 - x0, 0.5 * h)

    def box(width, top, bottom):
        return (int(cx - width / 2), int(y0 + top * h), int(cx + width / 2), int(y0 + bottom * h))

    return {
        "top": box(0.95 * w, 0.15, 0.52),
        "outerwear": box(1.05 * w, 0.14, 0.60),
        "dress": box(1.0 * w, 0.15, 0.80),
        "bottom": box(0.75 * w, 0.46, 0.97),
        "shoes": box(0.7 * w, 0.92, 1.0),
    }


def body_boxes(person: Image.Image) -> dict[str, tuple[int, int, int, int]]:
    """Garment regions from the pose skeleton, or from silhouette proportions as a fallback."""
    est = _pose_estimator()
    kp = est.keypoints(person) if est is not None else None
    boxes = pose_boxes(kp) if kp else None
    return boxes or region_boxes(person_mask(person))


class OverlayProvider:
    name = "overlay"

    def render(self, person: Image.Image, garments: list[GarmentInput]) -> Image.Image:
        canvas = person.convert("RGBA")
        boxes = body_boxes(person)
        for g in sorted(garments, key=lambda g: PAINT_ORDER.index(g.category) if g.category in PAINT_ORDER else 0):
            box = boxes.get(g.category)
            if box is None:
                continue
            x0, y0, x1, y1 = box
            bw, bh = max(x1 - x0, 1), max(y1 - y0, 1)
            cut = g.cutout.convert("RGBA")
            if g.category == "shoes":
                scale = min(bw / cut.width, bh / cut.height)
            else:  # garments are stretched to the band's height and fitted to its width
                scale = min(bw / cut.width, bh * 1.05 / cut.height)
            size = (max(int(cut.width * scale), 1), max(int(cut.height * scale), 1))
            cut = cut.resize(size, Image.LANCZOS)
            a = cut.split()[3].filter(ImageFilter.GaussianBlur(1.2))
            cut.putalpha(a.point(lambda v: int(v * 0.97)))
            _paste(canvas, cut, int(x0 + (bw - size[0]) / 2), y0)
        return canvas.convert("RGB")


def _paste(canvas: Image.Image, layer: Image.Image, x: int, y: int) -> None:
    """alpha_composite that tolerates layers hanging off the canvas edge."""
    left, top = max(-x, 0), max(-y, 0)
    right = min(layer.width, canvas.width - x)
    bottom = min(layer.height, canvas.height - y)
    if right <= left or bottom <= top:
        return
    canvas.alpha_composite(layer.crop((left, top, right, bottom)), dest=(x + left, y + top))


def pick_device() -> str:
    """CUDA GPU, then Apple silicon (MPS), then CPU."""
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) is not None and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class DiffusionProvider:
    name = "diffusion"

    def __init__(self, model_id: str, steps: int, fast: bool = False, lcm_lora: str = "") -> None:
        import torch
        from diffusers import AutoPipelineForInpainting

        self._torch = torch
        self.device = pick_device()
        dtype = torch.float16 if self.device in ("cuda", "mps") else torch.float32
        self.pipe = AutoPipelineForInpainting.from_pretrained(model_id, torch_dtype=dtype).to(self.device)
        self.fast = fast
        self.guidance = 7.0
        self.steps = steps
        self.size = 768
        if fast:
            # Latent Consistency LoRA: 4-6 denoising steps instead of 30, no classifier-free guidance.
            # This is what makes a realistic render practical on a laptop CPU or Apple silicon.
            from diffusers import LCMScheduler

            self.pipe.scheduler = LCMScheduler.from_config(self.pipe.scheduler.config)
            self.pipe.load_lora_weights(lcm_lora)
            self.pipe.fuse_lora()
            self.steps, self.guidance, self.size = min(steps, 6), 1.0, 512
        self._lock = threading.Lock()

    def render(self, person: Image.Image, garments: list[GarmentInput]) -> Image.Image:
        composite = OverlayProvider().render(person, garments)
        boxes = body_boxes(person)
        mask = Image.new("L", person.size, 0)
        m = np.zeros((person.size[1], person.size[0]), np.uint8)
        for g in garments:
            if g.category in boxes:
                x0, y0, x1, y1 = boxes[g.category]
                m[max(y0, 0):y1, max(x0, 0):x1] = 255
        mask = Image.fromarray(m).filter(ImageFilter.GaussianBlur(8))
        desc = ", ".join(g.description for g in garments)
        prompt = f"full body photo of a person wearing {desc}, realistic fabric, natural lighting, high quality"
        size = _fit64(person.size, self.size)
        with self._lock:
            out = self.pipe(
                prompt=prompt,
                negative_prompt=None if self.fast else "deformed, extra limbs, blurry, low quality",
                image=composite.resize(size), mask_image=mask.resize(size),
                strength=0.75, num_inference_steps=self.steps, guidance_scale=self.guidance,
                width=size[0], height=size[1],
            ).images[0]
        # Only the clothing region comes from the generated image: face, hands and background keep
        # the original pixels and full resolution (the model works at 512-768 px).
        return Image.composite(out.resize(person.size, Image.LANCZOS), person.convert("RGB"), mask)


def _fit64(size: tuple[int, int], target: int = 768) -> tuple[int, int]:
    w, h = size
    s = target / max(w, h)
    return (max(int(w * s) // 64 * 64, 64), max(int(h * s) // 64 * 64, 64))


class IdmVtonProvider:
    """Hosted IDM-VTON (Choi et al., 2024). API as published on the Space's "Use via API" page."""

    name = "idm_vton"

    def __init__(self, space: str) -> None:
        from gradio_client import Client

        self.client = Client(space)

    def render(self, person: Image.Image, garments: list[GarmentInput]) -> Image.Image:
        import tempfile

        from gradio_client import handle_file

        upper = next((g for g in garments if g.category in ("top", "outerwear", "dress")), None)
        if upper is None:
            raise ValueError("IDM-VTON needs a top, outer layer or dress")
        with tempfile.TemporaryDirectory() as tmp:
            pp, gp = f"{tmp}/person.jpg", f"{tmp}/garment.png"
            person.convert("RGB").save(pp)
            bg = Image.new("RGB", upper.cutout.size, "white")
            bg.paste(upper.cutout, mask=upper.cutout.split()[3])
            bg.save(gp)
            result = self.client.predict(
                dict={"background": handle_file(pp), "layers": [], "composite": None},
                garm_img=handle_file(gp), garment_des=upper.description,
                is_checked=True, is_checked_crop=False, denoise_steps=30, seed=42,
                api_name="/tryon",
            )
        path = result[0] if isinstance(result, (list, tuple)) else result
        return Image.open(path).convert("RGB")


_lock = threading.Lock()


@lru_cache
def _build(kind: str) -> TryOnProvider:
    s = get_settings()
    if kind == "diffusion":
        return DiffusionProvider(s.diffusion_model, s.diffusion_steps)
    if kind == "diffusion_fast":
        return DiffusionProvider(s.diffusion_fast_model, 4, fast=True, lcm_lora=s.lcm_lora)
    if kind == "idm_vton":
        return IdmVtonProvider(s.idm_vton_space)
    return OverlayProvider()


def get_provider(kind: str | None = None) -> TryOnProvider:
    with _lock:
        return _build(kind or get_settings().tryon)
