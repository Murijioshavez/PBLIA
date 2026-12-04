"""Servicio de inferencia PC08 (enderezado de hoja) - modo c.

/health  sin auth
/info    Basic auth (API_USER / API_PASSWORD desde .env)
/predict Basic auth, multipart con campo `file`; campos opcionales `view`
         (perfil | superior | superficie) y `h0_mm` (despegue antes del doblez).
"""

from __future__ import annotations

import json
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path

import cv2
import numpy as np
from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.security import HTTPBasic, HTTPBasicCredentials

from app import measure
from app.config import LABELS, VIEWS, get_settings, load_card
from app.surface import SurfaceModel
from app.surface_marks import SurfaceMarks

settings = get_settings()
card = load_card(settings.model_dir)
_model_file = settings.model_dir / "model.json"
surface_model = SurfaceModel.load(_model_file) if _model_file.exists() else None
_marks_file = settings.model_dir / "surface_marks.json"
surface_marks = SurfaceMarks.load(_marks_file) if _marks_file.exists() else None
MODEL_VERSION = card.get("model_version", "sin-modelo")
DATA_VERSION = card.get("data_version", "sin-datos")
LOG_FILE = Path(__file__).resolve().parent.parent / "logs" / "predictions.jsonl"

app = FastAPI(title="PBLIA PC08 · Enderezado de hoja", version="1.0.0")
security = HTTPBasic()


def check_auth(cred: HTTPBasicCredentials = Depends(security)) -> str:
    user, pwd = settings.api_user, settings.api_password
    if not user or not pwd:
        raise HTTPException(status_code=503, detail="Credenciales no configuradas (API_USER/API_PASSWORD)")
    ok = secrets.compare_digest(cred.username.encode(), user.encode()) and secrets.compare_digest(
        cred.password.encode(), pwd.encode()
    )
    if not ok:
        raise HTTPException(status_code=401, detail="No autorizado", headers={"WWW-Authenticate": "Basic"})
    return cred.username


@app.get("/health")
def health():
    return {"status": "ok", "station": settings.station, "model_loaded": surface_model is not None}


@app.get("/info")
def info(_: str = Depends(check_auth)):
    return {
        "team": "Sofás",
        "station": settings.station,
        "mode": "c",
        "api_version": app.version,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "labels": [*LABELS, *(surface_marks.classifiers if surface_marks else ())],
        "views": list(VIEWS),
        "model_version": MODEL_VERSION,
        "data_version": DATA_VERSION,
        "tolerancias": {
            "t_mm": settings.t_mm,
            "u_mm": settings.u_mm,
            "panda_mm": settings.panda_mm,
            "t_torcida_mm": settings.t_torcida_mm,
            "deformacion_max_mm": settings.deformacion_max_mm,
        },
        "superficie_umbral": surface_model.threshold if surface_model else None,
        "modelo": card.get("type"),
    }


def _decode(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR) if len(arr) else None
    if img is None:
        raise HTTPException(status_code=415, detail="El archivo no es una imagen válida (JPEG/PNG)")
    return img


def _conf_from_margin(value: float, limit: float, u: float) -> float:
    """Confianza del veredicto: 0.5 en el límite, sube con la distancia en unidades de U."""
    z = abs(value - limit) / max(u, 1e-6)
    return float(round(1 - 0.5 * np.exp(-z / 2), 3))


def _profile(img, h0_mm: float | None):
    s = settings
    g = measure.to_gray(img)
    if measure.is_backlit(g):
        m = measure.measure_profile_backlit(img, s.galga_mm, s.galga_roi_frac, s.mm_por_px_perfil)
    else:
        m = measure.measure_profile_field(img)
    meas = {"view": "perfil", "metodo": m.method, "tolerancia_mm": s.t_mm, "incertidumbre_mm": s.u_mm}
    if not m.ok:
        meas.update({"decision": "revision_manual", "motivo": m.reason})
        return "DEFECTO", 0.5, [], meas
    if m.value_mm is None:  # foto de campo: solo píxeles
        meas.update(
            {
                "deflexion_px": round(m.value_px, 2),
                "deflexion_mm": None,
                "decision": "revision_manual",
                "motivo": m.reason,
            }
        )
        return "DEFECTO", 0.3, [{"bbox": m.bbox, "score": 0.3, "label": "deflexion"}], meas
    d = m.value_mm
    dec = measure.guard_band(d, s.t_mm, s.u_mm)
    meas.update(
        {
            "deflexion_mm": round(d, 3),
            "deflexion_px": round(m.value_px, 2),
            "mm_por_px": round(m.mm_per_px, 4),
            "escala": m.scale_source,
            "x_max_px": m.x_px,
            "ruido_mesa_px": round(m.noise_px, 3),
        }
    )
    if m.reason:
        meas["nota"] = m.reason
    if h0_mm is not None:  # regla de aprobación h0 <= T y (h1 - h0) <= 3 mm; la imagen es h1
        deform = d - h0_mm
        meas.update({"h0_mm": h0_mm, "h1_mm": round(d, 3), "deformacion_mm": round(deform, 3)})
        if h0_mm > s.t_mm or deform > s.deformacion_max_mm + s.u_mm:
            dec = "rechazo"
    label = "panda" if d > s.panda_mm else "deflexion"
    meas["decision"] = dec
    if dec == "aprobado":
        return "OK", _conf_from_margin(d, s.t_mm, s.u_mm), [], meas
    conf = _conf_from_margin(d, s.t_mm, s.u_mm) if dec == "rechazo" else 0.5
    return "DEFECTO", conf, [{"bbox": m.bbox, "score": conf, "label": label}], meas


def _top(img):
    s = settings
    m = measure.measure_top_backlit(img, s.mm_por_px_superior)
    meas = {"view": "superior", "metodo": m.method, "tolerancia_mm": s.t_torcida_mm, "incertidumbre_mm": s.u_mm}
    if not m.ok:
        meas.update({"decision": "revision_manual", "motivo": m.reason})
        return "DEFECTO", 0.5, [], meas
    dec = measure.guard_band(m.value_mm, s.t_torcida_mm, s.u_mm)
    meas.update(
        {
            "torcida_mm": round(m.value_mm, 3),
            "torcida_px": round(m.value_px, 2),
            "mm_por_px": m.mm_per_px,
            "escala": m.scale_source,
            "decision": dec,
        }
    )
    conf = _conf_from_margin(m.value_mm, s.t_torcida_mm, s.u_mm)
    if dec == "aprobado":
        return "OK", conf, [], meas
    conf = conf if dec == "rechazo" else 0.5
    return "DEFECTO", conf, [{"bbox": m.bbox, "score": conf, "label": "torcida"}], meas


def _surface(img):
    if surface_model is None:
        raise HTTPException(status_code=503, detail="Modelo de superficie no cargado")
    score, bbox, _ = surface_model.score(img)
    thr = surface_model.threshold
    anomalo = score > thr
    meas = {
        "view": "superficie",
        "metodo": "anomalias_una_clase",
        "puntaje": round(score, 3),
        "umbral": round(thr, 3),
        "decision": "rechazo" if anomalo else "aprobado",
    }
    if surface_marks is not None and (marks := surface_marks.detect(img)):
        meas.update({"decision": "revision_manual", "metodo": "marcas_superficiales_supervisadas"})
        return "DEFECTO", 0.5, marks, meas
    # confianza: logística de la razón puntaje/umbral
    conf = float(round(1 / (1 + np.exp(-4 * (score / thr - 1))), 3))
    if anomalo:
        return "DEFECTO", conf, [{"bbox": bbox, "score": conf, "label": "enconchado"}], meas
    return "OK", round(1 - conf, 3), [], meas


def _log(entry: dict) -> None:
    try:
        LOG_FILE.parent.mkdir(exist_ok=True)
        with LOG_FILE.open("a") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass


@app.post("/predict")
async def predict(
    file: UploadFile = File(...),
    view: str | None = Form(None),
    h0_mm: float | None = Form(None),
    _: str = Depends(check_auth),
):
    data = await file.read()
    t0 = time.perf_counter()
    img = _decode(data)
    v = (view or measure.detect_view(img)).lower()
    if v not in VIEWS:
        raise HTTPException(status_code=422, detail=f"view debe ser uno de {VIEWS}")
    if v == "perfil":
        verdict, conf, dets, meas = _profile(img, h0_mm)
    elif v == "superior":
        verdict, conf, dets, meas = _top(img)
    else:
        verdict, conf, dets, meas = _surface(img)
    meas["vista_detectada_automaticamente"] = view is None
    H, W = img.shape[:2]
    for d in dets:  # caja siempre dentro de la imagen
        x, y, w, h = (int(round(z)) for z in d["bbox"])
        x, y = min(max(0, x), W - 1), min(max(0, y), H - 1)
        d["bbox"] = [x, y, max(1, min(w, W - x)), max(1, min(h, H - y))]
        d["score"] = float(round(d["score"], 3))
    resp = {
        "verdict": verdict,
        "confidence": float(round(conf, 3)),
        "mode": "c",
        "detections": dets,
        "measurements": meas,
        "image_size": [W, H],
        "inference_ms": round((time.perf_counter() - t0) * 1000, 1),
        "model_version": MODEL_VERSION,
        "data_version": DATA_VERSION,
    }
    _log({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), "file": file.filename, **resp})
    return resp
