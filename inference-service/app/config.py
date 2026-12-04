"""Configuración: params.yaml (versionado) + variables de entorno (despliegue)."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
LABELS = ("deflexion", "panda", "torcida", "enconchado")
VIEWS = ("perfil", "superior", "superficie")


def _load_params() -> dict:
    p = ROOT / "params.yaml"
    return yaml.safe_load(p.read_text()) if p.exists() else {"medicion": {}, "superficie": {}}


def _env_float(name: str, default: float) -> float:
    v = os.getenv(name.upper())
    return float(v) if v not in (None, "") else float(default)


@dataclass(frozen=True)
class Settings:
    t_mm: float
    u_mm: float
    panda_mm: float
    deformacion_max_mm: float
    galga_mm: float
    galga_roi_frac: float
    mm_por_px_perfil: float
    mm_por_px_superior: float
    t_torcida_mm: float
    model_dir: Path
    api_user: str | None
    api_password: str | None
    station: str


def get_settings() -> Settings:
    m = _load_params().get("medicion", {})
    models = Path(os.getenv("MODEL_DIR", ROOT / "models"))
    current = (models / "CURRENT").read_text().strip() if (models / "CURRENT").exists() else ""
    return Settings(
        t_mm=_env_float("t_mm", m.get("t_mm", 3.0)),
        u_mm=_env_float("u_mm", m.get("u_mm", 0.2)),
        panda_mm=_env_float("panda_mm", m.get("panda_mm", 6.0)),
        deformacion_max_mm=_env_float("deformacion_max_mm", m.get("deformacion_max_mm", 3.0)),
        galga_mm=_env_float("galga_mm", m.get("galga_mm", 3.0)),
        galga_roi_frac=_env_float("galga_roi_frac", m.get("galga_roi_frac", 0.12)),
        mm_por_px_perfil=_env_float("mm_por_px_perfil", m.get("mm_por_px_perfil", 0.27)),
        mm_por_px_superior=_env_float("mm_por_px_superior", m.get("mm_por_px_superior", 0.27)),
        t_torcida_mm=_env_float("t_torcida_mm", m.get("t_torcida_mm", 3.0)),
        model_dir=models / current if current else models,
        api_user=os.getenv("API_USER"),
        api_password=os.getenv("API_PASSWORD"),
        station=os.getenv("STATION", "PC08"),
    )


def load_card(model_dir: Path) -> dict:
    f = model_dir / "model_card.json"
    return json.loads(f.read_text()) if f.exists() else {}
