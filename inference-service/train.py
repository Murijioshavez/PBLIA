"""Train (fit) the PatchCore memory bank and calibrate the threshold.

    python train.py                      # uses data/split.json
    python train.py --promote            # also copy the result to models/current

Writes models/<model_version>/ with:
  memory_bank.npy  coreset of OK patch descriptors (float16)
  model_card.json  threshold, data_version, metrics, split sizes, params
  data_manifest.json  sha256 of every image used (train + val)

The data_version is a hash of that manifest, so any verdict returned by the
API (which echoes model_version and data_version) can be traced back to the
exact images used. If MLflow is installed the run is also logged to ./mlruns.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import statistics
from datetime import UTC, datetime
from pathlib import Path

import numpy as np

from app.model import PatchCore, load_image

ROOT = Path(__file__).resolve().parent


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(image_dir: Path, names: list[str]) -> list[dict]:
    return [{"file": n, "sha256": sha256(image_dir / n)} for n in sorted(names)]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", default="data/images/piezas")
    ap.add_argument("--split", default="data/split.json")
    ap.add_argument("--synthetic", default="data/images/sinteticos", help="synthetic defects for the test report")
    ap.add_argument("--image-size", type=int, default=448)
    ap.add_argument("--coreset", type=int, default=8000)
    ap.add_argument("--no-mask", action="store_true", help="score the whole image, background included")
    ap.add_argument(
        "--target-fpr",
        type=float,
        default=0.10,
        help="accepted false-alarm rate on OK validation pieces; threshold = (1 - fpr) quantile of their scores",
    )
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--promote", action="store_true", help="copy to models/current")
    ap.add_argument("--recalibrate", help="existing model dir: keep its memory bank, only recompute the threshold")
    args = ap.parse_args()

    image_dir = ROOT / args.images
    split = json.loads((ROOT / args.split).read_text(encoding="utf-8"))
    train_names, val_names, test_names = split["train"], split["val"], split["test"]

    data_manifest = {"train": manifest(image_dir, train_names), "val": manifest(image_dir, val_names)}
    data_version = "data-" + hashlib.sha256(json.dumps(data_manifest, sort_keys=True).encode()).hexdigest()[:12]

    if args.recalibrate:
        print(f"recalibrating {args.recalibrate} (memory bank kept) ...")
        model = PatchCore.load(ROOT / args.recalibrate)
    else:
        print(f"fitting on {len(train_names)} OK images ...")
        model = PatchCore.fit(
            [load_image(image_dir / n) for n in train_names],
            image_size=args.image_size,
            coreset_size=args.coreset,
            seed=args.seed,
            use_mask=not args.no_mask,
        )

    # Calibrate the threshold on held-out OK images only (no defect labels needed).
    # Policy: a missed defect costs more than a false alarm (QA confirms every
    # verdict), so we accept `target_fpr` false alarms on OK validation pieces.
    val_scores = [model.score(load_image(image_dir / n)) for n in val_names]
    threshold = float(np.quantile(val_scores, 1.0 - args.target_fpr))
    spread = statistics.pstdev(val_scores) or 0.1
    model.threshold = threshold
    model.score_scale = spread
    model.pixel_threshold = threshold * 0.9

    test_scores = [model.score(load_image(image_dir / n)) for n in test_names]
    metrics = {
        "val_ok_score_mean": round(statistics.mean(val_scores), 4),
        "val_ok_score_max": round(max(val_scores), 4),
        "test_ok_false_positive_rate": round(sum(s > threshold for s in test_scores) / len(test_scores), 4),
        "test_ok_n": len(test_scores),
    }

    synth_dir = ROOT / args.synthetic
    labels_file = synth_dir / "labels.json"
    if labels_file.exists():
        labels = json.loads(labels_file.read_text(encoding="utf-8"))
        synth_scores = [model.score(load_image(synth_dir / item["file"])) for item in labels]
        metrics["synthetic_defect_recall"] = round(sum(s > threshold for s in synth_scores) / len(synth_scores), 4)
        metrics["synthetic_defect_n"] = len(synth_scores)

    trained_at = datetime.now(UTC)
    model_version = f"patchcore-r18-{trained_at:%Y%m%d}-{data_version[5:11]}"
    model.meta.update(
        {
            "name": "patchcore-resnet18",
            "model_version": model_version,
            "data_version": data_version,
            "trained_at": trained_at.isoformat(),
            "threshold": round(threshold, 6),
            "score_scale": round(spread, 6),
            "pixel_threshold": round(model.pixel_threshold, 6),
            "train_images": len(train_names),
            "val_images": len(val_names),
            "params": {
                "image_size": model.image_size,
                "coreset": int(model.meta.get("coreset_size", args.coreset)),
                "target_fpr": args.target_fpr,
                "seed": args.seed,
                "piece_mask": model.use_mask,
            },
            "metrics": metrics,
            "scope": "b (veredicto + bounding boxes, sin clase)",
        }
    )

    out = ROOT / "models" / model_version
    model.save(out)
    (out / "data_manifest.json").write_text(json.dumps(data_manifest, indent=2), encoding="utf-8")
    print(json.dumps({"model_version": model_version, "data_version": data_version, **metrics}, indent=2))

    _log_mlflow(model.meta, out)

    if args.promote:
        current = ROOT / "models" / "current"
        if current.exists():
            shutil.rmtree(current)
        shutil.copytree(out, current)
        print(f"promoted {model_version} -> models/current")


def _log_mlflow(meta: dict, artifact_dir: Path) -> None:
    try:
        import mlflow
    except ImportError:
        return
    mlflow.set_tracking_uri(f"file:{ROOT / 'mlruns'}")
    mlflow.set_experiment("imacasa-pc08-patchcore")
    with mlflow.start_run(run_name=meta["model_version"]):
        mlflow.log_params({**meta["params"], "data_version": meta["data_version"]})
        mlflow.log_metrics({k: v for k, v in meta["metrics"].items() if isinstance(v, (int, float))})
        mlflow.log_artifacts(str(artifact_dir))


if __name__ == "__main__":
    main()
