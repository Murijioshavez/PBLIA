"""Medición geométrica de la hoja (no se entrena: se calibra).

Vista de perfil a contraluz: el mármol y la hoja salen oscuros, la luz que pasa
por la rendija entre ambos sale clara. Por columna se localizan, con precisión
subpíxel, el borde superior del mármol y el borde inferior de la hoja. La recta
de apoyo se ajusta con RANSAC sobre el borde del mármol y el despegue es

    delta_mm = s * max_x [ y_mesa(x) - y_hoja(x) ],   s = galga_mm / galga_px

Vista superior a contraluz (torcida): flecha máxima del lomo respecto a la cuerda.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np


@dataclass
class Measurement:
    ok: bool
    value_px: float = 0.0
    value_mm: float | None = None
    mm_per_px: float | None = None
    scale_source: str = "ninguna"
    method: str = ""
    bbox: list[int] = field(default_factory=lambda: [0, 0, 0, 0])
    x_px: int = 0
    noise_px: float = 0.0
    n_columns: int = 0
    reason: str = ""


# ---------------------------------------------------------------- utilidades
def to_gray(img: np.ndarray) -> np.ndarray:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return g.astype(np.float32)


def levels(g: np.ndarray) -> tuple[float, float, float]:
    dark, bright = float(np.percentile(g, 3)), float(np.percentile(g, 97))
    return dark, bright, (dark + bright) / 2.0


def is_backlit(g: np.ndarray) -> bool:
    """Contraluz = histograma bimodal con mucho fondo saturado y alto contraste."""
    dark, bright, thr = levels(g)
    if bright - dark < 100:
        return False
    frac_bright = float(np.mean(g > dark + 0.8 * (bright - dark)))
    frac_dark = float(np.mean(g < dark + 0.2 * (bright - dark)))
    return frac_bright > 0.30 and frac_dark > 0.05 and frac_bright + frac_dark > 0.80


def detect_view(img: np.ndarray) -> str:
    g = to_gray(img)
    if not is_backlit(g):
        return "superficie"
    _, _, thr = levels(g)
    band = g[-max(3, g.shape[0] // 25) :]
    return "perfil" if float(np.mean(band.mean(axis=0) < thr)) > 0.9 else "superior"


def _cross(col: np.ndarray, i_bright: int, i_dark: int, thr: float) -> float:
    """Posición subpíxel donde la intensidad cruza thr entre dos píxeles vecinos."""
    a, b = float(col[i_bright]), float(col[i_dark])
    if a == b:
        return float(i_dark)
    return i_bright + (a - thr) / (a - b) * (i_dark - i_bright)


def _ransac_line(x: np.ndarray, y: np.ndarray, tol: float = 1.0, iters: int = 200, seed: int = 0):
    rng = np.random.default_rng(seed)
    best = None
    n = len(x)
    for _ in range(iters):
        i, j = rng.choice(n, 2, replace=False)
        if x[i] == x[j]:
            continue
        m = (y[j] - y[i]) / (x[j] - x[i])
        c = y[i] - m * x[i]
        inl = np.abs(y - (m * x + c)) < tol
        if best is None or inl.sum() > best.sum():
            best = inl
    m, c = np.polyfit(x[best], y[best], 1)
    resid = y[best] - (m * x[best] + c)
    return float(m), float(c), float(np.std(resid)), best


def _medfilt(v: np.ndarray, w: int = 5) -> np.ndarray:
    p = w // 2
    vp = np.pad(v, p, mode="edge")
    return np.array([np.median(vp[i : i + w]) for i in range(len(v))])


# ---------------------------------------------------- perfil con contraluz
def measure_profile_backlit(
    img: np.ndarray, galga_mm: float, galga_roi_frac: float, mm_per_px_default: float
) -> Measurement:
    g = cv2.GaussianBlur(to_gray(img), (0, 0), 0.8)
    H, W = g.shape
    _, _, thr = levels(g)
    x_galga = int(W * galga_roi_frac)

    table_at: dict[int, float] = {}  # x -> borde superior del mármol donde hay rendija
    blade: dict[int, float] = {}  # x -> borde inferior de la hoja (hay rendija)
    dark_top: dict[int, float] = {}  # x -> tope del oscuro sin rendija (mesa sola o contacto)
    galga: dict[int, float] = {}  # x -> tope del oscuro en la zona de la galga
    for x in range(W):
        col = g[:, x]
        if col[-1] >= thr:
            continue  # sin mármol en esta columna
        i = H - 1
        while i > 0 and col[i - 1] < thr:
            i -= 1
        if i == 0:
            continue
        y_top = _cross(col, i - 1, i, thr)
        if x < x_galga:
            galga[x] = y_top
            continue
        k = i - 1
        while k > 0 and col[k] >= thr:
            k -= 1
        if col[k] < thr:
            table_at[x] = y_top
            blade[x] = _cross(col, k + 1, k, thr)
        else:
            dark_top[x] = y_top
    if len(blade) < 20:
        # sin rendija visible: o no hay hoja, o la hoja apoya en toda su longitud
        tops = np.array(list(dark_top.values()), float)
        if len(tops) > 50 and np.percentile(tops, 90) - np.percentile(tops, 10) > 3.0:
            return Measurement(
                ok=True,
                value_px=0.0,
                value_mm=0.0,
                mm_per_px=mm_per_px_default,
                scale_source="config",
                method="contraluz",
                n_columns=len(tops),
                reason="sin rendija visible: despegue menor que la resolución (~1 px)",
            )
        return Measurement(ok=False, method="contraluz", reason="no se encontró la hoja sobre la mesa")

    # La recta de la mesa se ajusta SOLO con columnas donde hay rendija: ahí el tope del
    # oscuro inferior es con certeza el mármol (en columnas de contacto es el lomo de la hoja).
    m, c, noise, _ = _ransac_line(
        np.array(list(table_at.keys()), float), np.array(list(table_at.values()), float), tol=1.0
    )

    gaps_x, gaps = [], []
    for x, yb in blade.items():
        gaps_x.append(x)
        gaps.append(m * x + c - yb)
    for x, yt in dark_top.items():
        if m * x + c - yt > 2.0:  # el oscuro sube sobre la mesa sin rendija: contacto
            gaps_x.append(x)
            gaps.append(0.0)
    order = np.argsort(gaps_x)
    gx = np.array(gaps_x, float)[order]
    gv = _medfilt(np.array(gaps, float)[order], 5)
    i_max = int(np.argmax(gv))
    d_px = float(gv[i_max])

    # escala con la galga (altura sobre la recta de la mesa)
    scale_src, s = "config", mm_per_px_default
    if galga:
        hv = np.array([m * x + c - y for x, y in galga.items()])
        sel = hv > 3.0
        if sel.sum() >= 5:
            hs = np.sort(hv[sel])
            k = len(hs)
            h_px = float(np.median(hs[k // 5 : k - k // 5])) if k >= 10 else float(np.median(hs))
            if h_px > 0:
                s, scale_src = galga_mm / h_px, "galga"

    # caja: tramo contiguo con despegue >= 50 % del máximo
    lo = i_max
    while lo > 0 and gv[lo - 1] >= 0.5 * d_px:
        lo -= 1
    hi = i_max
    while hi < len(gv) - 1 and gv[hi + 1] >= 0.5 * d_px:
        hi += 1
    x0, x1 = int(gx[lo]), int(gx[hi])
    y_mesa = m * gx[i_max] + c
    y0 = int(max(0, y_mesa - d_px - 10))
    y1 = int(min(H - 1, y_mesa + 10))
    return Measurement(
        ok=True,
        value_px=d_px,
        value_mm=d_px * s,
        mm_per_px=s,
        scale_source=scale_src,
        method="contraluz",
        bbox=[x0, y0, max(1, x1 - x0 + 1), max(1, y1 - y0)],
        x_px=int(gx[i_max]),
        noise_px=noise,
        n_columns=len(gx),
    )


# ------------------------------------------------- perfil sin contraluz (campo)
def measure_profile_field(img: np.ndarray, dark_thr: float = 45.0) -> Measurement:
    """Respaldo para fotos de campo sin contraluz: borde superior de la franja oscura
    (sombra/rendija bajo la hoja) contra la recta de apoyo. Solo en píxeles."""
    g = cv2.GaussianBlur(to_gray(img), (0, 0), 2)
    H, W = g.shape
    x_lo, x_hi = int(0.05 * W), int(0.95 * W)
    xs, ys = [], []
    for x in range(x_lo, x_hi, 4):
        col = g[:, x]
        dark = np.where(col < dark_thr)[0]
        if len(dark) < 15:
            continue
        runs = np.split(dark, np.where(np.diff(dark) > 3)[0] + 1)
        r = max(runs, key=len)
        if len(r) < 15:
            continue
        st = r[0]
        b0 = max(st - 60, 0)
        seg = col[b0 : st + 1]
        t = (seg.max() + col[st]) / 2
        idx = np.where(seg > t)[0]
        if len(idx) == 0 or idx[-1] >= len(seg) - 1:
            continue
        k = idx[-1]
        xs.append(x)
        ys.append(b0 + _cross(seg, k, k + 1, t))
    if len(xs) < 30:
        return Measurement(ok=False, method="campo", reason="no se encontró el borde de la hoja")
    xs, ys = np.array(xs, float), np.array(ys, float)
    ym = _medfilt(ys, 15)
    keep = np.abs(ys - ym) < 6
    xs, ys = xs[keep], _medfilt(ys[keep], 9)
    m, c = np.polyfit(xs, ys, 1)
    for _ in range(15):
        res = ys - (m * xs + c)
        sel = res >= np.percentile(res, 60)
        m, c = np.polyfit(xs[sel], ys[sel], 1)
    gap = (m * xs + c) - ys
    i = int(np.argmax(gap))
    noise = float(np.std((ys - (m * xs + c))[sel]))
    xi, ya, yb = int(xs[i]), float(ys[i]), float(m * xs[i] + c)
    return Measurement(
        ok=True,
        value_px=float(gap[i]),
        method="campo",
        bbox=[max(0, xi - 80), int(max(0, min(ya, yb) - 20)), 160, int(abs(yb - ya) + 40)],
        x_px=xi,
        noise_px=noise,
        n_columns=len(xs),
        reason="sin contraluz ni galga: valor en píxeles, no certificable en mm",
    )


# ----------------------------------------------------- vista superior (torcida)
def measure_top_backlit(img: np.ndarray, mm_per_px: float) -> Measurement:
    g = cv2.GaussianBlur(to_gray(img), (0, 0), 0.8)
    H, W = g.shape
    _, _, thr = levels(g)
    xs, ys = [], []
    for x in range(W):
        col = g[:, x]
        dk = np.where(col < thr)[0]
        if len(dk) < 3 or dk[0] == 0:
            continue
        i = int(dk[0])
        xs.append(x)
        ys.append(_cross(col, i - 1, i, thr))
    if len(xs) < 50:
        return Measurement(ok=False, method="contraluz_superior", reason="no se encontró la silueta")
    xs, ys = np.array(xs, float), np.array(ys, float)
    n = len(xs)
    a = 3  # cuerda por los extremos del lomo
    xa, ya = xs[:a].mean(), ys[:a].mean()
    xb, yb = xs[-a:].mean(), ys[-a:].mean()
    m = (yb - ya) / (xb - xa)
    dev = np.abs(ys - (ya + m * (xs - xa))) / np.sqrt(1 + m * m)
    dev = _medfilt(dev, 5)
    i = int(np.argmax(dev))
    d = float(dev[i])
    xi, yi = int(xs[i]), float(ys[i])
    yc = ya + m * (xs[i] - xa)
    return Measurement(
        ok=True,
        value_px=d,
        value_mm=d * mm_per_px,
        mm_per_px=mm_per_px,
        scale_source="config",
        method="contraluz_superior",
        bbox=[max(0, xi - 40), int(max(0, min(yi, yc) - 5)), 80, int(abs(yc - yi) + 10)],
        x_px=xi,
        n_columns=n,
    )


# ------------------------------------------------------------- banda de guarda
def guard_band(value_mm: float, t_mm: float, u_mm: float) -> str:
    """aprobado si v <= T-U; revision_manual si T-U < v <= T+U; rechazo si v > T+U."""
    if value_mm <= t_mm - u_mm:
        return "aprobado"
    if value_mm <= t_mm + u_mm:
        return "revision_manual"
    return "rechazo"
