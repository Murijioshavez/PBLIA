"""Imágenes sintéticas con verdad conocida (para pruebas de regresión y evaluación).

Se dibujan a 4x y se reducen por área, así los bordes quedan con valores intermedios
como en una cámara real y la medición subpíxel se pone a prueba.
"""

from __future__ import annotations

import cv2
import numpy as np

SS = 4  # sobremuestreo
BG, DARK = 235.0, 25.0


def _finish(canvas: np.ndarray, noise: float, seed: int) -> np.ndarray:
    h, w = canvas.shape[0] // SS, canvas.shape[1] // SS
    img = cv2.resize(canvas, (w, h), interpolation=cv2.INTER_AREA)
    rng = np.random.default_rng(seed)
    img = img + rng.normal(0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def synth_profile(
    delta_mm: float,
    mm_per_px: float = 0.27,
    tilt: float = 0.0,
    galga_mm: float = 3.0,
    noise: float = 2.0,
    seed: int = 0,
    H: int = 500,
    W: int = 1600,
) -> np.ndarray:
    """Vista de perfil a contraluz: mármol abajo, galga a la izquierda, hoja combada con
    contacto en los extremos y despegue máximo = delta_mm."""
    Hs, Ws = H * SS, W * SS
    u = (np.arange(Hs)[:, None] + 0.5) / SS  # coordenada vertical en píxeles originales
    xo = (np.arange(Ws)[None, :] + 0.5) / SS
    y_table = 0.8 * H + tilt * (xo - W / 2)
    canvas = np.full((Hs, Ws), BG, np.float32)
    canvas[u >= y_table] = DARK
    # galga
    g0, g1 = 0.04 * W, 0.09 * W
    gal = (xo >= g0) & (xo <= g1) & (u >= y_table - galga_mm / mm_per_px)
    canvas[gal] = DARK
    # hoja
    b0, b1 = 0.20 * W, 0.95 * W
    t = (xo - b0) / (b1 - b0)
    gap_px = np.clip((delta_mm / mm_per_px) * np.sin(np.pi * (t * 1.1 - 0.05)), 0, None)
    y_bot = y_table - gap_px
    thick = 12.0
    blade = (xo >= b0) & (xo <= b1) & (u <= y_bot) & (u >= y_bot - thick)
    canvas[blade] = DARK
    return _finish(canvas, noise, seed)


def synth_top(
    flecha_mm: float,
    mm_per_px: float = 0.27,
    tilt: float = 0.0,
    noise: float = 2.0,
    seed: int = 0,
    H: int = 400,
    W: int = 1600,
) -> np.ndarray:
    """Vista superior a contraluz: silueta de la hoja con el lomo arqueado (torcida)."""
    Hs, Ws = H * SS, W * SS
    u = (np.arange(Hs)[:, None] + 0.5) / SS
    xo = (np.arange(Ws)[None, :] + 0.5) / SS
    b0, b1 = 0.08 * W, 0.92 * W
    t = np.clip((xo - b0) / (b1 - b0), 0, 1)
    top = 0.35 * H + tilt * (xo - W / 2) + (flecha_mm / mm_per_px) * np.sin(np.pi * t)
    canvas = np.full((Hs, Ws), BG, np.float32)
    canvas[(xo >= b0) & (xo <= b1) & (u >= top) & (u <= top + 80)] = DARK
    return _finish(canvas, noise, seed)


def add_bands(gray: np.ndarray, amp: float, period_short: float = 1.5, along: bool = True, seed: int = 0) -> np.ndarray:
    """Superpone bandas de brillo suaves (lo que produce una superficie ondulada con luz
    rasante). amp = modulación relativa; periodo = period_short x lado corto de la hoja.
    along=True: las bandas cambian a lo largo de la hoja (lo observado en planta)."""
    g = gray.astype(np.float32)
    h, w = g.shape
    phi = np.random.default_rng(seed).uniform(0, 2 * np.pi)
    period = period_short * min(h, w)
    long_is_x = w >= h
    axis_x = long_is_x if along else not long_is_x
    n = w if axis_x else h
    mod = 1 + amp * np.sin(2 * np.pi * np.arange(n) / period + phi)
    mod = mod[None, :] if axis_x else mod[:, None]
    return np.clip(g * mod, 0, 255).astype(np.uint8)
