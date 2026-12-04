"""Modelo de superficie: tarjeta, umbral y comportamiento básico."""

import json
from pathlib import Path

import cv2
import numpy as np

from app.surface import FEATURES, SurfaceModel, image_features, tile_features
from app.synthetic import add_bands

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "models" / "CURRENT").read_text().strip()
MD = ROOT / "models" / VERSION


def test_model_card_completa():
    card = json.loads((MD / "model_card.json").read_text())
    for k in ("model_version", "data_version", "threshold", "features", "trained_on", "limitations"):
        assert k in card
    assert card["model_version"] == VERSION
    assert card["threshold"]["value"] > 0
    manifest = json.loads((MD / "data_manifest.json").read_text())
    assert manifest["data_version"] == card["data_version"]
    assert all(len(i["sha256"]) == 64 for i in manifest["items"])


def test_modelo_carga_y_umbral_coherente():
    m = SurfaceModel.load(MD / "model.json")
    assert m.mean.shape == (len(FEATURES),) and m.prec.shape == (len(FEATURES), len(FEATURES))
    card = json.loads((MD / "model_card.json").read_text())
    assert abs(m.threshold - card["threshold"]["value"]) < 1e-3


def test_descriptores_invariantes_a_ganancia():
    rng = np.random.default_rng(0)
    t = rng.normal(120, 10, (64, 64)).astype(np.float32)
    a, b = tile_features(t), tile_features(t * 1.5)
    assert np.allclose(a[:5], b[:5], rtol=0.05, atol=1e-3)


def test_bandas_fuertes_suben_el_puntaje():
    m = SurfaceModel.load(MD / "model.json")
    g = cv2.imread(str(ROOT / "samples" / "superficie_ok_DSC00475.png"), cv2.IMREAD_GRAYSCALE)
    base = m.image_score_from_features(image_features(g)[2])
    bandas = m.image_score_from_features(image_features(add_bands(g, 0.4, 0.75, seed=3))[2])
    assert bandas > base and bandas > m.threshold
