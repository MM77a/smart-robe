import io

import numpy as np
from PIL import Image

from conftest import garment_png
from smartrobe.ml.segment import GrabCutSegmenter, cutout
from smartrobe.ml.tagging import dominant_color, name_color


def test_plain_background_cutout_is_tight_and_transparent():
    img = Image.open(io.BytesIO(garment_png((190, 30, 40)))).convert("RGB")
    cut = cutout(img, GrabCutSegmenter())
    alpha = np.asarray(cut)[..., 3]
    assert cut.size[0] < img.size[0] * 0.75
    assert alpha.mean() > 200  # mostly garment after cropping
    assert dominant_color(cut)[0] == "red"


def test_name_color():
    assert name_color([20, 20, 20]) == "black"
    assert name_color([30, 40, 85]) == "navy"
    assert name_color([240, 240, 240]) == "white"
