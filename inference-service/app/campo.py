"""Medición de campo: despegue de la hoja apoyada en la placa de enderezado (fotos de planta).

Sin galga en la toma, así que el resultado es un ÍNDICE en píxeles, no milímetros.
Se usa sobre el recorte de la franja inferior de la foto (data/raw/campo/*, sin rostros),
a media resolución (2448 px de ancho).

1. Borde inferior de la hoja (claro arriba, oscuro abajo) trazado con programación dinámica
   (un camino continuo que maximiza el gradiente, así no salta a otros bordes).
2. Borde inferior del tubo del riel, 12-140 px más abajo, trazado igual. El riel es recto y
   está fijo, así que sirve de regla: la distorsión del lente y la perspectiva afectan igual
   a los dos bordes y se cancelan al restar.
3. gap(x) = riel - hoja. La referencia es una recta robusta ajustada a los puntos de menor gap
   (donde la hoja toca la placa). Despegue = percentil 98 de (gap - referencia).
"""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np
from scipy.signal import medfilt


@dataclass
class CampoResult:
    despegue_px: float  # a la resolución del recorte (media resolución)
    largo_px: float  # largo de hoja analizado
    relativo: float  # despegue / largo (sin unidades)
    pos_frac: float  # posición del máximo (0 = izquierda, 1 = derecha)
    xs: np.ndarray
    y_hoja: np.ndarray
    y_riel: np.ndarray


def _dp(cost: np.ndarray, maxdy: int = 2, pen: float = 0.5) -> np.ndarray:
    ny, nx = cost.shape
    S = np.full((ny, nx), -1e9)
    B = np.zeros((ny, nx), int)
    S[:, 0] = cost[:, 0]
    med = float(np.median(cost)) + 1e-6
    rows = np.arange(ny)
    for j in range(1, nx):
        best = np.full(ny, -1e9)
        arg = np.zeros(ny, int)
        for d in range(-maxdy, maxdy + 1):
            sh = np.roll(S[:, j - 1], d)
            if d > 0:
                sh[:d] = -1e9
            if d < 0:
                sh[d:] = -1e9
            m = sh - pen * abs(d) * med
            u = m > best
            best[u] = m[u]
            arg[u] = (rows - d)[u]
        S[:, j] = best + cost[:, j]
        B[:, j] = arg
    p = np.zeros(nx, int)
    p[-1] = int(np.argmax(S[:, -1]))
    for j in range(nx - 1, 0, -1):
        p[j - 1] = B[p[j], j]
    return p


def measure_campo(
    img: np.ndarray,
    band=(0.17, 0.79),
    x_range=(0.02, 0.88),
    step: int = 4,
    riel_off=(12, 140),
) -> CampoResult:
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    H, W = gray.shape
    g = cv2.GaussianBlur(gray.astype(np.float32), (0, 0), 2)
    G = np.zeros_like(g)
    G[2:-2] = g[:-4] - g[4:]  # > 0: claro arriba, oscuro abajo
    G = np.clip(G, 0, None)
    xs = np.arange(int(x_range[0] * W), int(x_range[1] * W), step)
    y0, y1 = int(band[0] * H), int(band[1] * H)
    yb = _dp(G[y0:y1][:, xs]) + y0
    o0, o1 = riel_off
    o1 = min(o1, H - 1 - int(yb.max()))
    cost = np.stack([G[yb[j] + o0 : yb[j] + o1, xs[j]] for j in range(len(xs))], 1)
    yr = _dp(cost, maxdy=3) + o0 + yb
    gap = medfilt((yr - yb).astype(float), 9)
    low = gap <= np.percentile(gap, 40)
    a, b = np.polyfit(xs[low], gap[low], 1)
    for _ in range(3):
        r = gap - (a * xs + b)
        keep = r <= np.percentile(r, 50)
        a, b = np.polyfit(xs[keep], gap[keep], 1)
    res = gap - (a * xs + b)
    d = float(np.percentile(res, 98))
    L = float(xs[-1] - xs[0])
    return CampoResult(d, L, d / L, float(xs[int(np.argmax(res))] / W), xs, yb, yr)
