"""Contract tests for the inference API (Entrega 2, section III)."""

from conftest import TEST_PASSWORD, TEST_USER, fake_piece, jpeg_bytes

AUTH = (TEST_USER, TEST_PASSWORD)


def post_image(client, data: bytes, name="machete.jpg", auth=AUTH):
    return client.post("/predict", files={"file": (name, data, "image/jpeg")}, auth=auth)


def test_health_is_public(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_info_requires_auth(client):
    r = client.get("/info")
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Basic")
    assert client.get("/info", auth=(TEST_USER, "wrong")).status_code == 401


def test_info_with_auth_has_metadata(client):
    r = client.get("/info", auth=AUTH)
    assert r.status_code == 200
    body = r.json()
    for key in ("equipo", "estacion", "version", "modo", "modelo", "timestamp"):
        assert key in body
    assert body["modo"] == "b"
    assert body["modelo"]["version"] == "test-model"


def test_predict_requires_auth(client):
    assert post_image(client, jpeg_bytes(fake_piece(1)), auth=None).status_code == 401


def test_predict_contract_mode_b(client):
    r = post_image(client, jpeg_bytes(fake_piece(7)))
    assert r.status_code == 200
    body = r.json()
    assert body["verdict"] in ("OK", "DEFECTO")
    assert 0.0 <= body["confidence"] <= 1.0
    assert body["mode"] == "b"
    assert isinstance(body["detections"], list)
    assert body["image_size"] == [320, 240]
    assert isinstance(body["inference_ms"], float)
    assert body["model_version"] == "test-model"  # traceability
    for det in body["detections"]:
        assert "label" not in det  # mode b: no class
        x, y, w, h = det["bbox"]
        assert 0 <= x and 0 <= y and w > 0 and h > 0
        assert x + w <= 320 and y + h <= 240
        assert 0.0 <= det["score"] <= 1.0


def test_defect_gets_a_box_over_it(client):
    body = post_image(client, jpeg_bytes(fake_piece(3, defect=True))).json()
    assert body["verdict"] == "DEFECTO"
    assert body["detections"], "a defect must come with at least one box"
    x, y, w, h = body["detections"][0]["bbox"]
    cx, cy = 157, 120  # centre of the painted blotch
    assert x <= cx <= x + w and y <= cy <= y + h


def test_ok_piece_has_no_boxes(client):
    body = post_image(client, jpeg_bytes(fake_piece(200))).json()
    if body["verdict"] == "OK":
        assert body["detections"] == []


def test_rejects_non_images(client):
    r = post_image(client, b"not an image", name="x.txt")
    assert r.status_code == 415


def test_missing_file_field(client):
    r = client.post("/predict", auth=AUTH)
    assert r.status_code == 422


def test_only_contract_routes_are_exposed(client):
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert client.get(path).status_code == 404
