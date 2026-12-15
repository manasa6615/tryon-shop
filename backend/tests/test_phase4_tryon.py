"""
Phase 4 mocked virtual try-on tests.
Runs against isolated temporary directories and SQLite DB so local shop.db,
uploads/, and results/ are never touched and real HF quota is never spent.
"""

from concurrent.futures import TimeoutError as FuturesTimeoutError
from datetime import datetime, timedelta
import io
import os
from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch
import uuid

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

TMP_ROOT = Path(tempfile.mkdtemp(prefix="tryon_p4_test_"))
TEST_DB = TMP_ROOT / "phase4_test.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["JWT_SECRET"] = "test-secret-for-phase4-verification-only-32chars"
os.environ["HF_TOKEN"] = "hf_dummy_secret_token_never_leak"
os.environ.pop("BLOB_READ_WRITE_TOKEN", None)
os.environ.pop("VERCEL_BLOB_READ_WRITE_TOKEN", None)
os.environ.pop("VERCEL_OIDC_TOKEN", None)
os.environ.pop("BLOB_STORE_ID", None)

from PIL import Image
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError

import db
import main
import storage
import tryon


def make_image_bytes(fmt: str, color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=color).save(buf, format=fmt)
    return buf.getvalue()


def setup_user_with_photo(client: TestClient, email: str):
    r = client.post(
        "/api/auth/register",
        json={"name": "TryOn Tester", "email": email, "password": "password123"},
    )
    assert r.status_code == 201, r.text
    token = r.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.put("/api/profile", json={"photo_consent": True}, headers=headers).status_code == 200
    up = client.post(
        "/api/profile/photo?slot=1",
        files={"file": ("person.png", make_image_bytes("PNG", (30, 80, 180)), "image/png")},
        headers=headers,
    )
    assert up.status_code == 200, up.text
    return token, up.json()["id"], headers


def run_phase4_tests():
    test_roots = {
        "uploads": TMP_ROOT / "uploads",
        "results": TMP_ROOT / "results",
        "garments": TMP_ROOT / "uploads" / "garments",
    }

    try:
        with patch.dict(storage.LOCAL_ROOTS, test_roots, clear=True):
            db.init_db()
            with TestClient(main.app) as client:
                _, user_id, headers = setup_user_with_photo(client, "p4@example.com")

                # Seed check
                products = client.get("/api/products").json()
                assert len(products) == 12
                prod_id = products[0]["id"]

                # Pre-seed local garment cache so test needs zero external network calls
                garment_key = f"prod_{prod_id}_{uuid.uuid5(uuid.NAMESPACE_URL, products[0]['image_url']).hex}.jpg"
                storage.save_private_bytes("garments", garment_key, make_image_bytes("JPEG", (200, 180, 150)), "image/jpeg")

                # 1. SUCCESS CASE via client.submit() + cache hit on repeat
                submit_calls = {"count": 0, "cancelled": 0}

                class SuccessJob:
                    def result(self, timeout=None):
                        assert timeout == tryon.TRYON_INFERENCE_TIMEOUT_SECONDS
                        fd, p = tempfile.mkstemp(prefix="mock_out_", suffix=".png")
                        os.close(fd)
                        Path(p).write_bytes(make_image_bytes("PNG", (50, 200, 100)))
                        return p

                    def cancel(self):
                        submit_calls["cancelled"] += 1

                class SuccessClient:
                    def __init__(self, *args, **kwargs):
                        pass

                    def submit(self, *args, **kwargs):
                        submit_calls["count"] += 1
                        return SuccessJob()

                with patch("gradio_client.Client", SuccessClient), \
                     patch("gradio_client.handle_file", side_effect=lambda p: {"path": p}):
                    res = client.post("/api/tryon", json={"product_id": prod_id}, headers=headers)
                assert res.status_code == 200, res.text
                body = res.json()
                assert body["status"] == "done"
                assert body["cached"] is False
                assert body["started_at"] is not None
                assert body["completed_at"] is not None
                assert submit_calls["count"] == 1

                # Poll status and view image
                st = client.get(f"/api/tryon/{body['job_id']}", headers=headers)
                assert st.status_code == 200 and st.json()["status"] == "done"
                img = client.get(f"/api/tryon/{body['job_id']}/image", headers=headers)
                assert img.status_code == 200 and img.headers["content-type"] == "image/png"

                # Repeat request should hit DB cache without calling HF again
                res_cached = client.post("/api/tryon", json={"product_id": prod_id}, headers=headers)
                assert res_cached.status_code == 200
                assert res_cached.json()["cached"] is True
                assert submit_calls["count"] == 1
                print("[PASS] 1. Success + timestamps + cache hit")

                # 2. FAILURE CASES (ZeroGPU quota, Space asleep, Queue full)
                garm_bytes = make_image_bytes("JPEG", (100, 100, 100))

                for err_msg, expected_substr in [
                    ("You have exceeded your ZeroGPU quota (429)", "quota"),
                    ("Space is sleeping / 503 service unavailable", "waking up"),
                    ("Queue is full! Please try again.", "queue"),
                ]:
                    class FailingJob:
                        def result(self, timeout=None):
                            raise RuntimeError(err_msg)

                        def cancel(self):
                            submit_calls["cancelled"] += 1

                    class FailingClient:
                        def __init__(self, *args, **kwargs):
                            pass

                        def submit(self, *args, **kwargs):
                            return FailingJob()

                    with patch("gradio_client.Client", FailingClient), \
                         patch("gradio_client.handle_file", side_effect=lambda p: {"path": p}):
                        f_res = client.post(
                            "/api/tryon",
                            files={"garment_file": ("g.jpg", garm_bytes, "image/jpeg")},
                            headers=headers,
                        )
                    assert f_res.status_code == 200, f_res.text
                    f_body = f_res.json()
                    assert f_body["status"] == "failed"
                    assert expected_substr in f_body["error"].lower(), f_body["error"]
                    assert f_body["completed_at"] is not None
                    assert "hf_dummy_secret_token" not in (f_body.get("debug_error") or "")
                print("[PASS] 2. HF error classification (ZeroGPU quota, Space asleep, Queue full)")

                # 3. TIMEOUT CASE (submit().result(timeout=240) raises TimeoutError -> cancel() + failed)
                cancels_before = submit_calls["cancelled"]

                class TimeoutJob:
                    def result(self, timeout=None):
                        raise FuturesTimeoutError("Timed out waiting on Gradio")

                    def cancel(self):
                        submit_calls["cancelled"] += 1

                class TimeoutClient:
                    def __init__(self, *args, **kwargs):
                        pass

                    def submit(self, *args, **kwargs):
                        return TimeoutJob()

                with patch("gradio_client.Client", TimeoutClient), \
                     patch("gradio_client.handle_file", side_effect=lambda p: {"path": p}):
                    t_res = client.post(
                        "/api/tryon",
                        files={"garment_file": ("g2.jpg", garm_bytes, "image/jpeg")},
                        headers=headers,
                    )
                assert t_res.status_code == 200, t_res.text
                t_body = t_res.json()
                assert t_body["status"] == "failed"
                assert "timed out" in t_body["error"].lower()
                assert submit_calls["cancelled"] == cancels_before + 1
                print("[PASS] 3. Inference timeout + job cancel + friendly failure")

                # 4. DUPLICATE REQUEST, PARTIAL UNIQUE INDEX & STALE JOB EXPIRY
                session = db.SessionLocal()
                try:
                    active_job = db.TryonJob(
                        user_id=user_id,
                        product_id=None,
                        photo_name="person.png",
                        garment_file="custom.jpg",
                        status="running",
                        started_at=datetime.utcnow() - timedelta(seconds=10),
                    )
                    session.add(active_job)
                    session.commit()
                    session.refresh(active_job)
                    active_id = active_job.id

                    # Verify DB-level partial unique index rejects a second active job for the same user
                    second_active = db.TryonJob(
                        user_id=user_id,
                        product_id=None,
                        photo_name="person.png",
                        garment_file="custom2.jpg",
                        status="queued",
                    )
                    session.add(second_active)
                    try:
                        session.commit()
                        raise AssertionError("Expected IntegrityError from partial unique index")
                    except IntegrityError:
                        session.rollback()
                finally:
                    session.close()

                calls_before_dup = submit_calls["count"]
                dup_res = client.post(
                    "/api/tryon",
                    files={"garment_file": ("g3.jpg", garm_bytes, "image/jpeg")},
                    headers=headers,
                )
                assert dup_res.status_code == 200, dup_res.text
                dup_body = dup_res.json()
                assert dup_body["duplicate"] is True
                assert dup_body["job_id"] == active_id
                assert dup_body["status"] == "running"
                assert submit_calls["count"] == calls_before_dup
                print("[PASS] 4a. Duplicate request & partial unique index enforced")

                # Age the active job beyond TRYON_STALE_TIMEOUT_SECONDS -> poll marks it failed
                session = db.SessionLocal()
                try:
                    stale = session.query(db.TryonJob).filter(db.TryonJob.id == active_id).first()
                    stale.started_at = datetime.utcnow() - timedelta(seconds=tryon.TRYON_STALE_TIMEOUT_SECONDS + 15)
                    session.commit()
                finally:
                    session.close()

                poll_stale = client.get(f"/api/tryon/{active_id}", headers=headers)
                assert poll_stale.status_code == 200
                assert poll_stale.json()["status"] == "failed"
                assert "timed out" in poll_stale.json()["error"].lower()
                assert poll_stale.json()["completed_at"] is not None
                print("[PASS] 4b. Stale job auto-expires to failed so user can retry")
    finally:
        shutil.rmtree(TMP_ROOT, ignore_errors=True)


if __name__ == "__main__":
    run_phase4_tests()
