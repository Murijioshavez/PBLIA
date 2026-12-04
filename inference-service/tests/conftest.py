import os

import cv2
import pytest

os.environ.setdefault("API_USER", "test-user")
os.environ.setdefault("API_PASSWORD", "test-password")

from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402

AUTH = (os.environ["API_USER"], os.environ["API_PASSWORD"])


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


@pytest.fixture(scope="session")
def auth():
    return AUTH


def png_bytes(img) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()
