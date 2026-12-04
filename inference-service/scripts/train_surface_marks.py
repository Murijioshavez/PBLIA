"""Ajusta un candidato local a partir de anotaciones en coordenadas normalizadas."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

import cv2
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from app.surface import SurfaceModel
from app.surface_marks import LABELS, MarkClassifier, SurfaceMarks, mark_features, resize_for_marks


def read_image(path: Path) -> np.ndarray:
    img = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Imagen inválida: {path.name}")
    return img


def training_pixels(
    img: np.ndarray,
    case: dict,
    label: str,
    rng: np.random.Generator,
    previous: MarkClassifier | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    features = mark_features(img, label)
    height, width, dimensions = features.shape
    positive = np.zeros((height, width), dtype=np.uint8)
    for mark in case.get("marks", []):
        if mark["label"] == label:
            x0, y0, x1, y1 = [round(a * b) for a, b in zip(mark["bounds"], (width, height, width, height), strict=True)]
            positive[y0:y1, x0:x1] = 1

    excluded = cv2.dilate(positive, np.ones((27, 27), dtype=np.uint8))
    local_y, local_x = np.where(cv2.dilate(positive, np.ones((100, 100), dtype=np.uint8)) > excluded)
    positives = features[positive.astype(bool)]
    candidates = rng.choice(height * width, size=min(20000, height * width), replace=False)
    negatives = features.reshape(-1, dimensions)[candidates[excluded.ravel()[candidates] == 0]]
    local_negatives = features[local_y, local_x]
    if len(local_negatives):
        sample = rng.choice(len(local_negatives), size=min(len(local_negatives), 3000), replace=False)
        negatives = np.vstack([negatives, local_negatives[sample]])
    if previous is not None:
        scores = previous.scores(features)
        scores[excluded.astype(bool)] = 0
        # Conserva los falsos positivos más fuertes de cada fotograma de entrenamiento.
        count = min(3500, scores.size)
        hard = np.argpartition(scores.ravel(), -count)[-count:]
        hard = hard[scores.ravel()[hard] > 0.35]
        negatives = np.vstack([negatives, features.reshape(-1, dimensions)[hard]])
    return positives, negatives


def train(cases: list[dict], thresholds: dict) -> dict:
    rng = np.random.default_rng(82)
    model = {}
    for label in LABELS:
        training = [case for case in cases if case.get("role") == "train"]
        if not any(mark["label"] == label for case in training for mark in case.get("marks", [])):
            continue
        previous = None
        for _ in range(2):
            examples = [
                training_pixels(resize_for_marks(read_image(Path(case["path"]))), case, label, rng, previous)
                for case in training
            ]
            positive = np.vstack([p for p, _ in examples])
            negative = np.vstack([n for _, n in examples])
            X = np.vstack([positive, negative])
            X = np.concatenate([X, X * X], axis=1)
            y = np.repeat([1, 0], [len(positive), len(negative)])
            scale = StandardScaler().fit(X)
            clf = LogisticRegression(class_weight="balanced", max_iter=1000).fit(scale.transform(X), y)
            weights = clf.coef_[0] / scale.scale_
            linear, squared = np.split(weights, 2)
            bias = float(clf.intercept_[0] - scale.mean_ @ weights)
            previous = MarkClassifier(
                linear.astype(np.float32), squared.astype(np.float32), bias, thresholds[label]["threshold"]
            )
        model[label] = {
            "weights": linear.tolist(),
            "squared_weights": squared.tolist(),
            "bias": bias,
            **thresholds[label],
        }
    if not model:
        raise ValueError("Se requiere al menos una marca anotada para entrenamiento")
    return model


def summarize(img: np.ndarray, case: dict, baseline: SurfaceModel, marks: SurfaceMarks) -> dict:
    height, width = img.shape[:2]
    score, box, _ = baseline.score(img)
    old = {"score": round(score, 4), "verdict": "DEFECTO" if score > baseline.threshold else "OK"}
    if score > baseline.threshold:
        old["bbox"] = box
    found = marks.detect(img)
    for detection in found:
        detection["score"] = round(detection["score"], 4)
    annotations = case.get("marks", [])
    expected = []
    for mark in annotations:
        x0, y0, x1, y1 = mark["bounds"]
        expected.append((mark["label"], (x0 + x1) * width / 2, (y0 + y1) * height / 2))

    def covers(bbox: list[int], x: float, y: float) -> bool:
        bx, by, w, h = bbox
        return bx <= x < bx + w and by <= y < by + h

    old_match = any(covers(box, x, y) for _, x, y in expected) if expected and "bbox" in old else False
    new_match = any(
        detection["label"] == label and covers(detection["bbox"], x, y)
        for detection in found
        for label, x, y in expected
    )
    return {
        "file": Path(case["path"]).name,
        "group": case["group"],
        "role": case["role"],
        "size": [width, height],
        "annotations": annotations,
        "baseline": old,
        "candidate_marks": found,
        "baseline_localized": old_match if expected else None,
        "candidate_localized": new_match if expected else None,
    }


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("annotations", type=Path)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--images-dir", type=Path, help="Carpeta de las fotos privadas indicadas en el manifiesto")
    args = parser.parse_args()
    if args.baseline.resolve() == args.output.resolve():
        parser.error("La carpeta de salida debe ser distinta de la carpeta del modelo base")
    data = json.loads(args.annotations.read_text(encoding="utf-8-sig"))
    cases = data["images"]
    version = data["model_version"]
    data_sha = hashlib.sha256(args.annotations.read_bytes())
    for case in cases:
        path = Path(case["path"])
        if not path.is_absolute():
            directory = (
                args.annotations.parent if case["role"] == "control" else (args.images_dir or args.annotations.parent)
            )
            path = directory / path
        digest = hashlib.sha256(path.read_bytes())
        if "sha256" in case and digest.hexdigest() != case["sha256"]:
            parser.error(f"La imagen no coincide con el manifiesto: {path.name}")
        case["path"] = str(path)
        data_sha.update(digest.digest())
    model = train(cases, data["thresholds"])
    args.output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(args.baseline / "model.json", args.output / "model.json")
    marks_path = args.output / "surface_marks.json"
    write_json(marks_path, model)
    card = json.loads((args.baseline / "model_card.json").read_text(encoding="utf-8"))
    card.update(
        {
            "model_version": version,
            "data_version": f"marcas-{data_sha.hexdigest()[:12]}",
            "type": "Superficie de una clase con localización supervisada de marcas para revisión",
            "surface_marks": {
                "training_images": sum(case["role"] == "train" for case in cases),
                "thresholds": {label: data["thresholds"][label] for label in model},
                "validation": "experimental_without_independent_pieces",
            },
        }
    )
    write_json(args.output / "model_card.json", card)
    baseline = SurfaceModel.load(args.baseline / "model.json")
    marks = SurfaceMarks.load(marks_path)
    results = [summarize(read_image(Path(case["path"])), case, baseline, marks) for case in cases]
    annotated = [row for row in results if row["annotations"]]
    write_json(
        args.output / "evaluation.json",
        {
            "baseline_version": baseline.version,
            "candidate": version,
            "localization": {
                "criterion": "localiza al menos un centro anotado, con la clase correcta para el candidato",
                "annotated_images": len(annotated),
                "baseline": sum(row["baseline_localized"] for row in annotated),
                "candidate": sum(row["candidate_localized"] for row in annotated),
                "validation": "comprobación sobre fotos relacionadas, sin piezas independientes",
            },
            "images": results,
        },
    )


if __name__ == "__main__":
    main()
