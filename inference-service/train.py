"""Etapa 2 (DVC): entrena el modelo de superficie con hojas OK y elige el umbral.

Umbral = cuantil q de los puntajes de imágenes OK no vistas (validación dejando una
imagen fuera, LOIO) x margen. Registra parámetros, métricas y artefactos en MLflow.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
import yaml

from app.surface import FEATURES, SurfaceModel, augment, image_features

ROOT = Path(__file__).resolve().parent
TRACKING = os.getenv("MLFLOW_TRACKING_URI", f"sqlite:///{ROOT / 'mlflow.db'}")
EXPERIMENT = "pc08-enderezado"
REGISTERED = "pc08-superficie"


def git_sha() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "sin-git"


def main() -> None:
    params = yaml.safe_load((ROOT / "params.yaml").read_text())
    sp = params["superficie"]
    manifest = json.loads((ROOT / "data/processed/manifest.json").read_text())
    ok = [i for i in manifest["items"] if i["vista"] == "superficie" and i["clase"] == "ok"]
    feats, aug = {}, {}
    n_aug = int(sp.get("aumentos", 0))
    for k, it in enumerate(ok):
        img = cv2.imread(str(ROOT / "data/raw" / it["path"]), cv2.IMREAD_GRAYSCALE)
        feats[it["path"]] = image_features(img, sp["alto_px"], sp["tile"], sp["stride"])[2]
        # aumentos: solo entran al ajuste de los pliegues donde la imagen es de entrenamiento
        aug[it["path"]] = [
            image_features(a, sp["alto_px"], sp["tile"], sp["stride"])[2]
            for a in augment(img, n_aug, seed=sp["semilla"] + k)
        ]

    # validación dejando una hoja física fuera
    hojas = sorted({i["hoja"] for i in ok})
    loio = {}
    for h in hojas:
        tr = np.vstack(
            [feats[i["path"]] for i in ok if i["hoja"] != h] + [x for i in ok if i["hoja"] != h for x in aug[i["path"]]]
        )
        mu, prec = SurfaceModel.fit_gaussian(tr)
        m = SurfaceModel(mu, prec, 0.0, sp["alto_px"], sp["tile"], sp["stride"])
        for i in ok:
            if i["hoja"] == h:
                loio[i["path"]] = m.image_score_from_features(feats[i["path"]])
    scores = np.array(list(loio.values()))
    threshold = float(np.quantile(scores, sp["cuantil_umbral"]) * sp["margen_umbral"])

    X = np.vstack(list(feats.values()) + [x for v in aug.values() for x in v])
    mu, prec = SurfaceModel.fit_gaussian(X)
    version = f"superficie-{sp['version']}"
    model = SurfaceModel(mu, prec, threshold, sp["alto_px"], sp["tile"], sp["stride"], version)

    out = ROOT / "models" / version
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    model.save(out / "model.json")
    shutil.copy(ROOT / "data/processed/manifest.json", out / "data_manifest.json")
    card = {
        "model_version": version,
        "data_version": manifest["data_version"],
        "type": "Gaussiana de una clase (Mahalanobis) sobre descriptores de brillo por parche",
        "features": FEATURES,
        "trained_on": {"ok_images": len(ok), "hojas": len(hojas), "tiles": int(len(X))},
        "threshold": {
            "value": round(threshold, 4),
            "rule": f"cuantil {sp['cuantil_umbral']} de puntajes OK en validación LOIO x {sp['margen_umbral']}",
            "loio_ok_scores": {k: round(v, 3) for k, v in loio.items()},
        },
        "medicion": params["medicion"],
        "git_sha": git_sha(),
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "limitations": [
            "5 imágenes OK de superficie de una sola visita con luz no controlada: el umbral es provisional.",
            "Las 48 fotos de campo (data/raw/campo) miden despegue, no superficie: la hoja se ve de canto.",
            "Aumentos probados (6 y 12 por imagen): no mejoran la separación OK/sospechosa; quedan en 0.",
            "No hay hojas con enconchado confirmado por planta; la evaluación de defectos es sintética o sospechosa.",
        ],
    }
    (out / "model_card.json").write_text(json.dumps(card, indent=1, ensure_ascii=False))
    (ROOT / "models" / "CURRENT").write_text(version + "\n")

    # ---------------------------------------------------------------- MLflow
    import mlflow

    mlflow.set_tracking_uri(TRACKING)
    mlflow.set_experiment(EXPERIMENT)
    with mlflow.start_run(run_name=f"train-{version}") as run:
        mlflow.set_tags({"data_version": manifest["data_version"], "git_sha": card["git_sha"], "stage": "train"})
        mlflow.log_params({f"sup.{k}": v for k, v in sp.items()})
        mlflow.log_params({f"med.{k}": v for k, v in params["medicion"].items()})
        mlflow.log_metrics(
            {
                "threshold": threshold,
                "n_ok_images": len(ok),
                "n_tiles": len(X),
                "loio_ok_score_max": float(scores.max()),
                "loio_ok_score_median": float(np.median(scores)),
            }
        )
        mlflow.log_artifacts(str(out), artifact_path="model_files")
        info = mlflow.pyfunc.log_model(
            name="model",
            python_model=str(ROOT / "app" / "mlflow_model.py"),
            artifacts={"model_json": str(out / "model.json")},
            code_paths=[str(ROOT / "app")],
        )
        mv = mlflow.register_model(info.model_uri, REGISTERED)
        (ROOT / "reports").mkdir(exist_ok=True)
        (ROOT / "reports" / "train_run.json").write_text(
            json.dumps(
                {
                    "run_id": run.info.run_id,
                    "registered_model": REGISTERED,
                    "model_registry_version": mv.version,
                    "model_version": version,
                    "threshold": threshold,
                },
                indent=1,
            )
        )
    short = {k.split("/")[-1]: round(v, 2) for k, v in loio.items()}
    print(f"{version}: umbral={threshold:.3f}  LOIO OK={short}")


if __name__ == "__main__":
    main()
