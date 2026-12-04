"""Medición de campo (fotos de planta sin galga): índice de despegue en px."""

import numpy as np
import pytest

from app.campo import measure_campo


def synth_campo(lift_px: float, tilt: float = 0.01, H: int = 533, W: int = 2448, seed: int = 0) -> np.ndarray:
    """Franja de la foto de planta: hoja clara apoyada en la placa, línea oscura bajo su borde,
    placa gris y borde inferior del tubo del riel. La punta (derecha) se levanta lift_px."""
    rng = np.random.default_rng(seed)
    x = np.arange(W)
    t = np.clip((x - 0.55 * W) / (0.25 * W), 0, 1)
    y_b = 230 + tilt * x - lift_px * t**2  # borde inferior de la hoja
    y_r = 275 + tilt * x  # borde inferior del tubo del riel (~45 px bajo la hoja, como en planta)
    yy = np.arange(H)[:, None]
    img = np.full((H, W), 60.0)
    img[(yy > y_b - 25) & (yy <= y_b)] = 225  # cara de la hoja
    img[(yy > y_b) & (yy <= y_b + 4)] = 35  # sombra bajo el borde
    img[(yy > y_b + 4) & (yy <= y_r)] = 165  # placa / tubo
    img[yy > y_r] = 25
    img += rng.normal(0, 3, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


@pytest.mark.parametrize("lift", [0.0, 15.0, 40.0])
def test_campo_recupera_despegue(lift):
    r = measure_campo(synth_campo(lift))
    assert abs(r.despegue_px - lift) <= 3.0


def test_campo_ordena_hojas():
    vals = [measure_campo(synth_campo(v, seed=k)).despegue_px for k, v in enumerate([5, 20, 45])]
    assert vals[0] < vals[1] < vals[2]


def test_campo_maximo_en_la_punta():
    assert measure_campo(synth_campo(40.0)).pos_frac > 0.7
