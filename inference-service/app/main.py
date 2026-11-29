"""Inference API for the IMACASA visual inspection demo.

Endpoints (contract of Entrega 2):
  GET  /health   no auth  -> {"status": "ok"}
  GET  /info     Basic    -> team, station, version, mode, model, timestamp
  POST /predict  Basic    -> multipart field "file" -> verdict JSON (mode "b")

The interactive docs are disabled so the public surface is exactly these
three routes.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
import secrets
import threading
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from PIL import UnidentifiedImageError

from app.model import PatchCore, load_image

TEAM = os.getenv("TEAM_NAME", "Sofas")
STATION = os.getenv("STATION", "PC08 - Enderezado")
VERSION = os.getenv("APP_VERSION", "2.0.0")
MODE = "b"
USERNAME = os.getenv("API_USER") or os.getenv("MOCK_USER", "imacasa")
PASSWORD = os.getenv("API_PASSWORD") or os.getenv("MOCK_PASSWORD", "")
MODEL_DIR = Path(os.getenv("MODEL_DIR", Path(__file__).resolve().parent.parent / "models" / "current"))
PREDICTION_LOG = os.getenv("PREDICTION_LOG", "")  # JSONL path for monitoring; empty = disabled
MAX_UPLOAD_BYTES = int(os.getenv("MAX_UPLOAD_MB", "15")) * 1024 * 1024

log = logging.getLogger("inference")

state: dict = {"model": None}
_log_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["model"] = PatchCore.load(MODEL_DIR)
    yield


app = FastAPI(title="IMACASA inference", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
security = HTTPBasic(auto_error=False)


def require_credentials(credentials: HTTPBasicCredentials | None = Depends(security)) -> str:
    """HTTP Basic auth with constant-time comparison."""
    valid = (
        credentials is not None
        and PASSWORD != ""
        and secrets.compare_digest(credentials.username.encode(), USERNAME.encode())
        and secrets.compare_digest(credentials.password.encode(), PASSWORD.encode())
    )
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized",
            headers={"WWW-Authenticate": 'Basic realm="imacasa"'},
        )
    return credentials.username


def model_info(model: PatchCore) -> dict:
    meta = model.meta
    return {
        "name": meta.get("name", "patchcore-resnet18"),
        "version": meta.get("model_version", "unknown"),
        "data_version": meta.get("data_version", "unknown"),
        "trained_at": meta.get("trained_at"),
        "threshold": meta.get("threshold"),
        "train_images": meta.get("train_images"),
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/info")
def info(_: str = Depends(require_credentials)) -> dict:
    return {
        "equipo": TEAM,
        "estacion": STATION,
        "version": VERSION,
        "modo": MODE,
        "modelo": model_info(state["model"]),
        "timestamp": datetime.now(UTC).isoformat(),
    }


@app.post("/predict")
def predict(file: UploadFile = File(...), _: str = Depends(require_credentials)) -> dict:
    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Image too large")
    try:
        image = load_image(io.BytesIO(data))
    except (UnidentifiedImageError, OSError):
        raise HTTPException(status_code=415, detail="File is not a supported image") from None

    model: PatchCore = state["model"]
    result = model.predict(image)
    meta = model.meta

    response = {
        "verdict": result.verdict,
        "confidence": result.confidence,
        "mode": MODE,
        "detections": [{"bbox": d.bbox, "score": d.score} for d in result.detections],
        "image_size": list(result.image_size),
        "inference_ms": result.inference_ms,
        # Traceability (extra fields): which model and data produced this verdict.
        "anomaly_score": result.score,
        "threshold": round(model.threshold, 4),
        "model_version": meta.get("model_version", "unknown"),
        "data_version": meta.get("data_version", "unknown"),
    }
    _log_prediction(data, response)
    return response


def _log_prediction(data: bytes, response: dict) -> None:
    """Append one line per prediction: input for drift / degradation monitoring."""
    if not PREDICTION_LOG:
        return
    record = {
        "ts": datetime.now(UTC).isoformat(),
        "image_sha256": hashlib.sha256(data).hexdigest(),
        "verdict": response["verdict"],
        "confidence": response["confidence"],
        "anomaly_score": response["anomaly_score"],
        "n_detections": len(response["detections"]),
        "inference_ms": response["inference_ms"],
        "model_version": response["model_version"],
        "data_version": response["data_version"],
    }
    try:
        path = Path(PREDICTION_LOG)
        path.parent.mkdir(parents=True, exist_ok=True)
        with _log_lock, path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record) + "\n")
    except OSError:
        log.warning("could not write prediction log", exc_info=True)
