import io
import os
import sys
import tempfile
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

_tmp = tempfile.mkdtemp(prefix="smartrobe-test-")
os.environ.setdefault("SMARTROBE_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.setdefault("SMARTROBE_MEDIA_DIR", f"{_tmp}/media")
os.environ.setdefault("SMARTROBE_EMBEDDER", "simple")  # fast and offline; CLIP has its own opt-in test
os.environ.setdefault("SMARTROBE_SEGMENTER", "grabcut")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DEMO = Path(__file__).resolve().parents[2] / "demo"


def garment_png(color=(30, 40, 80), shape="rect", size=(300, 360)) -> bytes:
    """A flat garment-like shape on a white studio background."""
    im = Image.new("RGB", size, "white")
    d = ImageDraw.Draw(im)
    w, h = size
    if shape == "rect":
        d.rectangle([w * 0.2, h * 0.15, w * 0.8, h * 0.85], fill=color)
    else:
        d.ellipse([w * 0.15, h * 0.3, w * 0.85, h * 0.7], fill=color)
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from smartrobe.main import app

    with TestClient(app) as c:
        yield c
