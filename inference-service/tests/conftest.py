"""Test fixtures: a tiny PatchCore fitted on synthetic images.

CI must not depend on the real photos (they are not in git), so the API
contract is tested against a small model built on the fly from random
"table + dark handle" images. It uses the committed ONNX backbone, no download needed.
"""

import io
import os
import random
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

TEST_USER, TEST_PASSWORD = "imacasa", "test-pass"


def fake_piece(seed: int, defect: bool = False, size=(320, 240)) -> Image.Image:
    rng = random.Random(seed)
    img = Image.new("RGB", size, (124, 116, 104))
    d = ImageDraw.Draw(img)
    for _ in range(60):  # table texture
        x, y = rng.randrange(size[0]), rng.randrange(size[1])
        c = rng.randint(90, 150)
        d.point((x, y), fill=(c, c - 8, c - 20))
    d.rounded_rectangle([90, 90, 230, 150], radius=12, fill=(25, 25, 25))  # handle
    if defect:
        d.ellipse([140, 105, 175, 135], fill=(200, 90, 30))  # orange blotch
    return img


def jpeg_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


@pytest.fixture(scope="session")
def model_dir(tmp_path_factory) -> Path:
    from app.model import PatchCore

    model = PatchCore.fit([fake_piece(i) for i in range(6)], image_size=128, coreset_size=500)
    val = [model.score(fake_piece(100 + i)) for i in range(3)]
    model.threshold = max(val) * 1.05
    model.pixel_threshold = model.threshold * 0.9
    model.meta.update(
        {
            "threshold": model.threshold,
            "pixel_threshold": model.pixel_threshold,
            "score_scale": 0.1,
            "model_version": "test-model",
            "data_version": "data-test",
        }
    )
    out = tmp_path_factory.mktemp("model")
    model.save(out)
    return out


@pytest.fixture(scope="session")
def client(model_dir):
    os.environ["MODEL_DIR"] = str(model_dir)
    os.environ["API_USER"] = TEST_USER
    os.environ["API_PASSWORD"] = TEST_PASSWORD
    import importlib

    from fastapi.testclient import TestClient

    import app.main as main

    importlib.reload(main)
    with TestClient(main.app) as c:
        yield c
