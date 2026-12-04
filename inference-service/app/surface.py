"""Modelo de superficie (enconchado): detección de anomalías de una sola clase.

Se entrena SOLO con hojas OK. Cada imagen se orienta con el eje largo horizontal, se
escala a una altura fija y se corta en parches. Por parche se calculan 7 descriptores
de brillo normalizados por la media local (invariantes a la ganancia de la cámara):

  0 banding     std del brillo de baja frecuencia sin la tendencia lineal / media
  1 textura     std de la alta frecuencia / media (marcas de esmerilado)
  2 grad_lp     gradiente medio de la baja frecuencia / media
  3 curv_lp     |segunda derivada| máxima del perfil de baja frecuencia / media
  4 direccion   log(var perfil a lo largo / var perfil a lo ancho)
  5 saturacion  fracción de píxeles casi saturados (reflejo especular)
  6 sombra      fracción de píxeles muy oscuros

Modelo: gaussiana multivariante (media + covarianza Ledoit-Wolf) sobre parches OK.
Puntaje del parche = distancia de Mahalanobis. Puntaje de la imagen = percentil 75 de
sus parches: el enconchado es una deformación extensa, no un punto, y el máximo reacciona
a reflejos especulares aislados. La caja es el parche con el puntaje más alto.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

FEATURES = ["banding", "textura", "grad_lp", "curv_lp", "direccion", "saturacion", "sombra"]


@dataclass
class Prep:
    gray: np.ndarray  # imagen normalizada (eje largo horizontal, alto fijo)
    rotated: bool
    scale: float  # px originales por px normalizado


def prepare(img: np.ndarray, alto_px: int = 128) -> Prep:
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    rotated = g.shape[0] > g.shape[1]
    if rotated:
        g = cv2.rotate(g, cv2.ROTATE_90_CLOCKWISE)
    scale = g.shape[0] / alto_px
    w = max(alto_px, int(round(g.shape[1] / scale)))
    g = cv2.resize(g, (w, alto_px), interpolation=cv2.INTER_AREA)
    return Prep(g.astype(np.float32), rotated, scale)


def _detrend(p: np.ndarray) -> np.ndarray:
    h, w = p.shape
    yy, xx = np.mgrid[0:h, 0:w]
    A = np.c_[xx.ravel(), yy.ravel(), np.ones(h * w)]
    coef, *_ = np.linalg.lstsq(A, p.ravel(), rcond=None)
    return p - (A @ coef).reshape(h, w)


def tile_features(t: np.ndarray) -> np.ndarray:
    mu = float(t.mean()) + 1e-3
    lp = cv2.GaussianBlur(t, (0, 0), 4)
    hp = t - lp
    lpd = _detrend(lp)
    gy, gx = np.gradient(lp)
    prof_x = lp.mean(axis=0)
    prof_y = lp.mean(axis=1)
    curv = max(np.abs(np.diff(prof_x, 2)).max(), np.abs(np.diff(prof_y, 2)).max())
    return np.array(
        [
            lpd.std() / mu,
            hp.std() / mu,
            np.hypot(gx, gy).mean() / mu,
            curv / mu * 10.0,
            np.log((_detrend(prof_x[None, :]).var() + 1e-3) / (_detrend(prof_y[:, None]).var() + 1e-3)) / 10.0,
            float(np.mean(t > 245)),
            float(np.mean(t < 15)),
        ],
        dtype=np.float64,
    )


def tiles(prep: Prep, tile: int = 64, stride: int = 32):
    g = prep.gray
    h, w = g.shape
    out = []
    for y in range(0, max(1, h - tile + 1), stride):
        for x in range(0, max(1, w - tile + 1), stride):
            out.append(((x, y), g[y : y + tile, x : x + tile]))
    return out


def image_features(img: np.ndarray, alto_px=128, tile=64, stride=32):
    prep = prepare(img, alto_px)
    tl = tiles(prep, tile, stride)
    X = np.stack([tile_features(t) for _, t in tl])
    return prep, [pos for pos, _ in tl], X


class SurfaceModel:
    AGG_Q = 75  # percentil de parches que define el puntaje de la imagen

    def __init__(self, mean, prec, threshold, alto_px=128, tile=64, stride=32, version="sin-version"):
        self.mean = np.asarray(mean, float)
        self.prec = np.asarray(prec, float)
        self.threshold = float(threshold)
        self.alto_px, self.tile, self.stride = alto_px, tile, stride
        self.version = version

    # ------------------------------------------------------------ entrenamiento
    @staticmethod
    def fit_gaussian(X: np.ndarray):
        from sklearn.covariance import LedoitWolf

        lw = LedoitWolf().fit(X)
        return lw.location_, lw.precision_

    def image_score_from_features(self, X: np.ndarray) -> float:
        return float(np.percentile(self.tile_scores(X), self.AGG_Q))

    def tile_scores(self, X: np.ndarray) -> np.ndarray:
        d = X - self.mean
        return np.sqrt(np.einsum("ij,jk,ik->i", d, self.prec, d))

    # -------------------------------------------------------------- inferencia
    def score(self, img: np.ndarray):
        prep, pos, X = image_features(img, self.alto_px, self.tile, self.stride)
        s = self.tile_scores(X)
        img_score = float(np.percentile(s, self.AGG_Q))
        i = int(np.argmax(s))
        x, y = pos[i]
        k = prep.scale
        bx, by, bw, bh = x * k, y * k, self.tile * k, self.tile * k
        if prep.rotated:  # deshacer el giro de 90° horario
            H0 = img.shape[0]
            bx, by, bw, bh = by, H0 - (bx + bw), bh, bw
        H, W = img.shape[:2]
        bx, by = max(0, int(bx)), max(0, int(by))
        bw, bh = int(min(bw, W - bx)), int(min(bh, H - by))
        return img_score, [bx, by, max(1, bw), max(1, bh)], s

    # ---------------------------------------------------------------- archivo
    def to_dict(self) -> dict:
        return {
            "type": "gaussian_mahalanobis_tiles",
            "features": FEATURES,
            "version": self.version,
            "mean": self.mean.tolist(),
            "precision": self.prec.tolist(),
            "threshold": self.threshold,
            "aggregation": f"p{self.AGG_Q}_de_parches",
            "alto_px": self.alto_px,
            "tile": self.tile,
            "stride": self.stride,
        }

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=1))

    @classmethod
    def load(cls, path: Path) -> SurfaceModel:
        d = json.loads(Path(path).read_text())
        return cls(d["mean"], d["precision"], d["threshold"], d["alto_px"], d["tile"], d["stride"], d["version"])


def augment(img: np.ndarray, n: int = 6, seed: int = 0) -> list[np.ndarray]:
    """Aumentos fotométricos y geométricos suaves que imitan lo que cambia entre tomas reales:
    espejo, giro de ±3°, recorte-escala 88-100 %, gamma 0.8-1.25 (exposición) y ruido de sensor.
    Solo se aplican a las imágenes de ENTRENAMIENTO de cada pliegue, nunca a la de validación."""
    rng = np.random.default_rng(seed)
    g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    out = []
    for _ in range(n):
        a = g.copy()
        if rng.random() < 0.5:
            a = a[:, ::-1]
        if rng.random() < 0.5:
            a = a[::-1, :]
        h, w = a.shape
        M = cv2.getRotationMatrix2D((w / 2, h / 2), float(rng.uniform(-3, 3)), float(rng.uniform(1.0, 1.06)))
        a = cv2.warpAffine(np.ascontiguousarray(a), M, (w, h), borderMode=cv2.BORDER_REFLECT)
        s = float(rng.uniform(0.88, 1.0))
        ch, cw = int(h * s), int(w * s)
        y, x = int(rng.integers(0, h - ch + 1)), int(rng.integers(0, w - cw + 1))
        a = a[y : y + ch, x : x + cw].astype(np.float32)
        a = 255.0 * (a / 255.0) ** float(rng.uniform(0.8, 1.25))
        a = a + rng.normal(0, float(rng.uniform(0.5, 3.0)), a.shape)
        out.append(np.clip(a, 0, 255).astype(np.uint8))
    return out
