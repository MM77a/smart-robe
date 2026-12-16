from PIL import Image, ImageDraw

from smartrobe.ml import tryon


def test_overlay_without_pose_model_uses_silhouette(monkeypatch):
    """When the pose model can't be loaded or finds no person, garments still land on the body."""
    monkeypatch.setattr(tryon, "_pose_estimator", lambda: None)
    person = Image.new("RGB", (300, 600), "white")
    ImageDraw.Draw(person).rectangle([110, 20, 190, 580], fill=(120, 90, 70))
    garment = Image.new("RGBA", (200, 240), (20, 40, 160, 255))
    out = tryon.OverlayProvider().render(person, [tryon.GarmentInput("top", garment, "blue shirt")])
    assert out.size == person.size
    r, g, b = out.convert("RGB").getpixel((150, 140))
    assert b > r and b > 100   # torso is now covered by the blue top


def test_pick_device_is_known():
    assert tryon.pick_device() in ("cuda", "mps", "cpu")
