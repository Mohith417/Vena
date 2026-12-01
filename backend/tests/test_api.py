import io
import time

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)


def png_bytes(array: np.ndarray) -> bytes:
    buf = io.BytesIO()
    Image.fromarray(array).save(buf, format="PNG")
    return buf.getvalue()


def wait_for_job(job_id: str, timeout: float = 90.0) -> dict:
    deadline = time.time() + timeout
    payload: dict = {}
    while time.time() < deadline:
        response = client.get(f"/api/jobs/{job_id}")
        assert response.status_code == 200, response.text
        payload = response.json()
        if payload["status"] in {"done", "error"}:
            return payload
        time.sleep(0.1)
    raise AssertionError(f"job did not finish in time: {payload}")


def test_health_and_root():
    health = client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert "cuda" in body and "device" in body

    root = client.get("/")
    assert root.status_code == 200
    assert root.json()["name"] == "Vena API"


def test_full_restoration_flow(sample):
    upload = client.post(
        "/api/restore",
        files={"file": ("damaged.png", png_bytes(sample.damaged), "image/png")},
        data={"sensitivity": "0.6"},
    )
    assert upload.status_code == 202, upload.text
    created = upload.json()
    assert created["mask_source"] == "detected"
    assert created["image_width"] == sample.damaged.shape[1]

    final = wait_for_job(created["job_id"])
    assert final["status"] == "done", final
    result = final["result"]
    assert result["damaged_pixels"] > 0
    assert 0 <= result["mean_confidence"] <= 100
    assert result["quality"]["quality_before"] >= 0

    for kind in ("original", "mask", "overlay", "restored", "confidence", "heatmap", "difference"):
        image = client.get(f"/api/jobs/{created['job_id']}/images/{kind}")
        assert image.status_code == 200, kind
        assert image.headers["content-type"] == "image/png"
        assert image.content[:8] == b"\x89PNG\r\n\x1a\n"

    report = client.get(f"/api/jobs/{created['job_id']}/report")
    assert report.status_code == 200
    assert report.json()["inpaint_backend"] == "classical"


def test_manual_mask_is_used(sample):
    upload = client.post(
        "/api/restore",
        files={
            "file": ("damaged.png", png_bytes(sample.damaged), "image/png"),
            "mask": ("mask.png", png_bytes(sample.mask), "image/png"),
        },
    )
    assert upload.status_code == 202
    assert upload.json()["mask_source"] == "provided"

    final = wait_for_job(upload.json()["job_id"])
    assert final["status"] == "done"
    assert final["result"]["detection_backend"] == "manual"
    # The painted mask covers ~6% of the sample image.
    assert 1.0 < final["result"]["damage_percent"] < 30.0


def test_detect_endpoint_returns_mask(sample):
    response = client.post(
        "/api/detect",
        files={"file": ("damaged.png", png_bytes(sample.damaged), "image/png")},
    )
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"
    assert 0.0 <= float(response.headers["x-damage-ratio"]) <= 1.0


def test_rejects_wrong_type():
    response = client.post("/api/restore", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert response.status_code == 415


def test_rejects_oversized_upload():
    payload = b"\x89PNG\r\n\x1a\n" + b"0" * (11 * 1024 * 1024)
    response = client.post("/api/restore", files={"file": ("big.png", payload, "image/png")})
    assert response.status_code == 413


def test_rejects_corrupt_image():
    response = client.post("/api/restore", files={"file": ("broken.png", b"not-an-image", "image/png")})
    assert response.status_code == 400


def test_unknown_job_is_404():
    assert client.get("/api/jobs/deadbeef").status_code == 404
    assert client.get("/api/jobs/deadbeef/images/restored").status_code == 404
    assert client.delete("/api/jobs/deadbeef").status_code == 404


def test_delete_job(sample):
    upload = client.post(
        "/api/restore",
        files={"file": ("damaged.png", png_bytes(sample.damaged), "image/png")},
    )
    job_id = upload.json()["job_id"]
    wait_for_job(job_id)

    assert client.delete(f"/api/jobs/{job_id}").status_code == 204
    assert client.get(f"/api/jobs/{job_id}").status_code == 404
