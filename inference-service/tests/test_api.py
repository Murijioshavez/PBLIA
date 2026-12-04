"""Contrato del servicio (rúbrica) + modo c."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from app.config import LABELS
from app.synthetic import synth_profile, synth_top
from tests.conftest import png_bytes

SAMPLES = Path(__file__).resolve().parent.parent / "samples"
KEYS = {"verdict", "confidence", "mode", "detections", "image_size", "inference_ms"}


def post(client, auth, data: bytes, name="img.png", **form):
    return client.post("/predict", auth=auth, files={"file": (name, data, "image/png")}, data=form)


def check_contract(j):
    assert KEYS <= j.keys()
    assert j["verdict"] in {"OK", "DEFECTO"}
    assert 0.0 <= j["confidence"] <= 1.0
    assert j["mode"] == "c"
    assert isinstance(j["inference_ms"], float)
    W, H = j["image_size"]
    for d in j["detections"]:
        assert set(d) == {"bbox", "score", "label"}
        assert d["label"] in LABELS
        x, y, w, h = d["bbox"]
        assert all(isinstance(v, int) for v in d["bbox"])
        assert 0 <= x < W and 0 <= y < H and w > 0 and h > 0 and x + w <= W and y + h <= H
        assert 0.0 <= d["score"] <= 1.0
    if j["verdict"] == "DEFECTO" and j["measurements"]["decision"] == "rechazo":
        assert j["detections"], "un rechazo debe localizar el defecto"
    assert j["model_version"] and j["data_version"]


def test_health_sin_auth(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_info_requiere_auth(client, auth):
    assert client.get("/info").status_code == 401
    assert client.get("/info", auth=("x", "y")).status_code == 401
    r = client.get("/info", auth=auth)
    assert r.status_code == 200
    j = r.json()
    assert j["mode"] == "c" and set(j["labels"]) == set(LABELS)
    assert j["tolerancias"]["t_mm"] > 0
    assert j["team"] == "Sofás" and j["station"] == "PC08"
    assert j["api_version"] and j["model_version"] and j["data_version"]
    assert datetime.fromisoformat(j["timestamp"]).utcoffset() == timedelta(0)


def test_predict_requiere_auth(client):
    r = client.post("/predict", files={"file": ("a.png", png_bytes(synth_top(1.0)), "image/png")})
    assert r.status_code == 401


def test_predict_rechaza_no_imagen(client, auth):
    r = client.post("/predict", auth=auth, files={"file": ("a.txt", b"no soy una imagen", "text/plain")})
    assert r.status_code == 415


def test_predict_sin_archivo(client, auth):
    assert client.post("/predict", auth=auth).status_code == 422


def test_predict_vista_invalida(client, auth):
    assert post(client, auth, png_bytes(synth_top(1.0)), view="lateral").status_code == 422


@pytest.mark.parametrize(
    "delta,verdict,decision,label",
    [
        (1.5, "OK", "aprobado", None),
        (3.0, "DEFECTO", "revision_manual", "deflexion"),
        (4.0, "DEFECTO", "rechazo", "deflexion"),
        (7.5, "DEFECTO", "rechazo", "panda"),
    ],
)
def test_modo_c_perfil(client, auth, delta, verdict, decision, label):
    r = post(client, auth, png_bytes(synth_profile(delta, seed=int(delta * 10))))
    assert r.status_code == 200
    j = r.json()
    check_contract(j)
    m = j["measurements"]
    assert m["view"] == "perfil" and m["vista_detectada_automaticamente"]
    assert m["escala"] == "galga"
    assert abs(m["deflexion_mm"] - delta) <= m["incertidumbre_mm"]
    assert m["tolerancia_mm"] == 3.0
    assert j["verdict"] == verdict and m["decision"] == decision
    assert [d["label"] for d in j["detections"]] == ([label] if label else [])


def test_modo_c_regla_h0_h1(client, auth):
    # h1 = 2.5 mm medido; h0 = 3.5 mm declarado > T -> rechazo aunque h1 esté en tolerancia
    j = post(client, auth, png_bytes(synth_profile(2.5, seed=3)), h0_mm="3.5").json()
    assert j["measurements"]["decision"] == "rechazo"
    j = post(client, auth, png_bytes(synth_profile(2.5, seed=3)), h0_mm="1.0").json()
    assert j["measurements"]["decision"] == "aprobado"
    assert abs(j["measurements"]["deformacion_mm"] - 1.5) <= 0.2


def test_modo_c_torcida(client, auth):
    j = post(client, auth, png_bytes(synth_top(4.5, seed=1))).json()
    check_contract(j)
    assert j["measurements"]["view"] == "superior"
    assert j["detections"][0]["label"] == "torcida"
    assert abs(j["measurements"]["torcida_mm"] - 4.5) <= 0.2


def test_modo_c_superficie_samples(client, auth):
    ok = (SAMPLES / "superficie_ok_DSC00475.png").read_bytes()
    j = post(client, auth, ok).json()
    check_contract(j)
    assert j["measurements"]["view"] == "superficie" and j["verdict"] == "OK"
    bad = (SAMPLES / "superficie_bandas_sinteticas.png").read_bytes()
    j = post(client, auth, bad).json()
    check_contract(j)
    assert j["verdict"] == "DEFECTO" and j["detections"][0]["label"] == "enconchado"


def test_foto_campo_no_certifica_mm(client, auth):
    data = (SAMPLES / "perfil_foto_campo_DSC00476.jpg").read_bytes()
    j = post(client, auth, data, name="campo.jpg", view="perfil").json()
    check_contract(j)
    assert j["measurements"]["deflexion_mm"] is None
    assert j["measurements"]["decision"] == "revision_manual"
