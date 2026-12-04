"""Detector supervisado de marcas locales en fotografías de superficie."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

LABELS = ("mancha_superficial", "marca_lineal")
MAX_SIDE = 1600


def resize_for_marks(img: np.ndarray) -> np.ndarray:
    height, width = img.shape[:2]
    scale = min(1.0, MAX_SIDE / max(height, width))
    return cv2.resize(img, (max(1, round(width * scale)), max(1, round(height * scale))), interpolation=cv2.INTER_AREA)


def mark_features(img: np.ndarray, label: str) -> np.ndarray:
    lab = cv2.cvtColor(img.astype(np.float32) / 255, cv2.COLOR_BGR2LAB)
    light, red, yellow = cv2.split(lab)
    if label == "mancha_superficial":
        near_red = cv2.GaussianBlur(red, (0, 0), 2)
        near_yellow = cv2.GaussianBlur(yellow, (0, 0), 2)
        ambient_red = cv2.GaussianBlur(red, (0, 0), 12)
        ambient_yellow = cv2.GaussianBlur(yellow, (0, 0), 12)
        ambient_light = cv2.GaussianBlur(light, (0, 0), 12)
        return np.stack(
            [
                light,
                near_red,
                near_yellow,
                ambient_red,
                ambient_yellow,
                near_red - ambient_red,
                near_yellow - ambient_yellow,
                ambient_light,
                light - ambient_light,
            ],
            axis=-1,
        )

    # Una línea fina persiste a lo largo de su eje y tiene poco ancho transversal.
    narrow = light - cv2.GaussianBlur(light, (0, 0), 2)
    wide = light - cv2.GaussianBlur(light, (0, 0), 7)
    local_texture = cv2.blur(np.abs(narrow), (25, 17))
    signed_ridge = cv2.blur(narrow, (17, 1))
    return np.stack(
        [
            light,
            red,
            yellow,
            local_texture,
            np.abs(signed_ridge),
            np.abs(cv2.blur(narrow, (39, 1))),
            np.abs(cv2.blur(wide, (39, 1))),
            np.abs(signed_ridge) / (1 + local_texture),
            np.abs(cv2.blur(narrow, (1, 17))),
            np.abs(signed_ridge - cv2.blur(narrow, (17, 5))),
        ],
        axis=-1,
    )


def strongest_region(scores: np.ndarray, label: str, threshold: float) -> tuple[list[int], float] | None:
    mask = (scores >= threshold).astype(np.uint8)
    kernel = (2, 9) if label == "marca_lineal" else (3, 3)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones(kernel, dtype=np.uint8))
    count, regions, stats, _ = cv2.connectedComponentsWithStats(mask)
    peaks = np.zeros(count, dtype=np.float32)
    np.maximum.at(peaks, regions, scores)
    best_box, best_score = None, 0.0
    for i, (x, y, w, h, area) in enumerate(stats[1:], start=1):
        if label == "marca_lineal":
            plausible_shape = w >= 18 and h <= 20 and w >= 4 * h
        else:
            short, long = min(w, h), max(w, h)
            plausible_shape = area >= 20 and short >= 7 and long <= 3 * short and long <= 0.07 * max(scores.shape)
        if plausible_shape and peaks[i] > best_score:
            best_box = [int(x), int(y), int(w), int(h)]
            best_score = float(peaks[i])
    return (best_box, best_score) if best_box is not None else None


@dataclass(frozen=True)
class MarkClassifier:
    weights: np.ndarray
    squared_weights: np.ndarray
    bias: float
    threshold: float
    fine_threshold: float | None = None

    def scores(self, features: np.ndarray) -> np.ndarray:
        logits = features @ self.weights + (features * features) @ self.squared_weights + self.bias
        return 1 / (1 + np.exp(-np.clip(logits, -30, 30)))


@dataclass(frozen=True)
class SurfaceMarks:
    classifiers: dict[str, MarkClassifier]

    @classmethod
    def load(cls, path: Path) -> SurfaceMarks:
        data = json.loads(path.read_text(encoding="utf-8"))
        return cls(
            {
                label: MarkClassifier(
                    np.asarray(model["weights"], dtype=np.float32),
                    np.asarray(model["squared_weights"], dtype=np.float32),
                    model["bias"],
                    model["threshold"],
                    model.get("fine_threshold"),
                )
                for label, model in data.items()
            }
        )

    def detect(self, img: np.ndarray) -> list[dict]:
        height, width = img.shape[:2]
        resized = resize_for_marks(img)
        small_height, small_width = resized.shape[:2]
        detections = []
        for label, classifier in self.classifiers.items():
            scores = classifier.scores(mark_features(resized, label))
            result = strongest_region(scores, label, classifier.fine_threshold) if classifier.fine_threshold else None
            if result is None:
                result = strongest_region(scores, label, classifier.threshold)
            if result is None:
                continue
            (x, y, w, h), score = result
            x0, y0 = int(x * width / small_width), int(y * height / small_height)
            x1 = int(np.ceil((x + w) * width / small_width))
            y1 = int(np.ceil((y + h) * height / small_height))
            detections.append({"bbox": [x0, y0, x1 - x0, y1 - y0], "score": score, "label": label})
        return sorted(detections, key=lambda result: result["score"], reverse=True)
