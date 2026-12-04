"""Regresión de la medición: sintéticas con despegue conocido, error <= U = 0.2 mm."""

import numpy as np
import pytest

from app.measure import detect_view, guard_band, measure_profile_backlit, measure_top_backlit
from app.synthetic import synth_profile, synth_top

U = 0.2
CASOS = [  # (despegue mm, mm/px, inclinación de cámara, ruido)
    (0.8, 0.27, 0.0, 2.0),
    (1.5, 0.27, 0.002, 2.0),
    (1.9, 0.25, -0.003, 3.0),
    (2.1, 0.30, 0.001, 2.0),
    (2.6, 0.27, 0.004, 4.0),
    (2.9, 0.22, 0.0, 2.0),
    (3.1, 0.33, -0.002, 3.0),
    (4.0, 0.27, 0.001, 2.0),
    (6.0, 0.24, -0.004, 2.0),
    (8.0, 0.27, 0.003, 3.0),
]


@pytest.mark.parametrize("delta,s,tilt,noise", CASOS)
def test_despegue_error_menor_que_U(delta, s, tilt, noise):
    m = measure_profile_backlit(synth_profile(delta, s, tilt, 3.0, noise, seed=int(delta * 100)), 3.0, 0.12, 0.27)
    assert m.ok and m.scale_source == "galga"
    assert abs(m.value_mm - delta) <= U, (delta, m.value_mm)
    assert abs(m.mm_per_px - s) / s < 0.02  # la galga recupera la escala con < 2 % de error


def test_sin_rendija_es_cero():
    m = measure_profile_backlit(synth_profile(0.0, seed=1), 3.0, 0.12, 0.27)
    assert m.ok and m.value_mm == 0.0


def test_caja_en_el_punto_maximo():
    img = synth_profile(3.5, seed=2)
    m = measure_profile_backlit(img, 3.0, 0.12, 0.27)
    x, y, w, h = m.bbox
    assert x <= m.x_px <= x + w
    W = img.shape[1]
    assert abs(m.x_px - (0.20 + 0.75 * 0.5) * W) < 0.05 * W  # máximo al centro de la hoja


@pytest.mark.parametrize("f", [0.5, 2.0, 3.0, 5.0])
def test_torcida(f):
    m = measure_top_backlit(synth_top(f, tilt=0.002, seed=int(f * 10)), 0.27)
    assert abs(m.value_mm - f) <= U


def test_banda_de_guarda():
    assert guard_band(2.79, 3.0, 0.2) == "aprobado"
    assert guard_band(3.0, 3.0, 0.2) == "revision_manual"
    assert guard_band(3.21, 3.0, 0.2) == "rechazo"
    assert guard_band(1.79, 2.0, 0.2) == "aprobado"  # meta de planta T = 2 mm


def test_detecta_vista():
    assert detect_view(synth_profile(2.0)) == "perfil"
    assert detect_view(synth_top(2.0)) == "superior"
    rng = np.random.default_rng(0)
    assert detect_view(rng.normal(140, 20, (200, 800)).clip(0, 255).astype(np.uint8)) == "superficie"
