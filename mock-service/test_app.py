import base64
import importlib
import os

os.environ["MOCK_USER"] = "imacasa"
os.environ["MOCK_PASSWORD"] = "test-pass"

import app as app_module  # noqa: E402

importlib.reload(app_module)

from fastapi.testclient import TestClient  # noqa: E402

client = TestClient(app_module.app)


def basic(user: str, password: str) -> dict:
    token = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {token}"}


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_info_requires_credentials():
    response = client.get("/info")
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Basic")


def test_info_rejects_wrong_password():
    assert client.get("/info", headers=basic("imacasa", "nope")).status_code == 401


def test_info_with_credentials():
    response = client.get("/info", headers=basic("imacasa", "test-pass"))
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"equipo", "estacion", "version", "timestamp"}
    assert body["estacion"].startswith("PC08")


def test_only_two_endpoints_are_exposed():
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
