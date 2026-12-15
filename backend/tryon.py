from concurrent.futures import TimeoutError as FuturesTimeoutError
import io
import logging
import os
import tempfile
import urllib.request
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import httpx

# Module-level logger.  FastAPI / uvicorn will capture this via the root logger.
# We NEVER log HF_TOKEN or other secrets here.
logger = logging.getLogger("tryon")

from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

# Import database models, dependencies, authentication, and storage
from auth import get_current_user
from db import Product, SessionLocal, TryonJob, User, get_db
from storage import (
    is_blob_enabled,
    materialize_for_processing,
    read_private_bytes,
    save_private_bytes,
    to_local_path,
)

# -----------------------------------------------------------------------------
# Configuration & Secret Loading
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Project rule: HF_TOKEN read from backend/.env / env only. Never hardcode or print.
HF_TOKEN = os.getenv("HF_TOKEN")

# 4 MB limit for custom garment uploads (matches Vercel ~4.5 MB request body cap)
MAX_GARMENT_SIZE_BYTES = 4 * 1024 * 1024
ALLOWED_GARMENT_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

# Inference & stale-job timeouts (chosen below Vercel Hobby's 300s maxDuration)
TRYON_INFERENCE_TIMEOUT_SECONDS = 240
TRYON_STALE_TIMEOUT_SECONDS = 270
ACTIVE_JOB_STATUSES = ("queued", "running", "pending")

router = APIRouter(prefix="/tryon", tags=["Virtual Try-On"])


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------
class TryonJobResponse(BaseModel):
    job_id: int
    status: str
    message: str
    cached: bool = False
    duplicate: bool = False
    result_url: Optional[str] = None
    error: Optional[str] = None
    debug_error: Optional[str] = None
    created_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class TryonStatusResponse(BaseModel):
    id: int
    user_id: int
    product_id: Optional[int] = None
    photo_name: str
    garment_file: str
    status: str
    result_file: Optional[str] = None
    # Friendly message shown to the user on failure
    error: Optional[str] = None
    # Short technical reason for developers/debugging (never shown to users in the UI)
    debug_error: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# -----------------------------------------------------------------------------
# Background Task Worker for Hugging Face IDM-VTON
# -----------------------------------------------------------------------------
def _cleanup_temp_output(output_filepath: Optional[str]) -> None:
    """Remove temporary output file created by gradio_client inside tempdir."""
    if not output_filepath:
        return
    try:
        out_path = Path(output_filepath).resolve()
        tmp_root = Path(tempfile.gettempdir()).resolve()
        if tmp_root in out_path.parents and out_path.is_file():
            out_path.unlink()
    except OSError:
        pass


def classify_hf_error(exc: Exception) -> tuple[str, str]:
    """
    Map Hugging Face / Gradio / timeout exceptions to clear user-facing messages
    plus a capped 200-char debug summary (never embedding HF_TOKEN).
    """
    error_str = str(exc)
    lower = error_str.lower()

    if isinstance(exc, (TimeoutError, FuturesTimeoutError, httpx.TimeoutException)) or "timed out" in lower or "timeout" in lower:
        friendly_msg = (
            "The virtual try-on timed out after waiting over 4 minutes. "
            "The AI fitting server may be busy — please try again."
        )
    elif any(kw in lower for kw in ("zerogpu", "quota", "429", "too many requests", "rate limit", "exceeded")):
        friendly_msg = (
            "The AI fitting room has hit its temporary GPU quota limit. "
            "Please wait a minute and try again."
        )
    elif any(kw in lower for kw in ("sleeping", "paused", "building", "starting", "loading", "503", "502", "connect", "unavailable")):
        friendly_msg = (
            "The AI fitting room server is currently waking up or temporarily unavailable. "
            "Please wait 30–60 seconds and try again."
        )
    elif any(kw in lower for kw in ("queue", "busy", "full")):
        friendly_msg = (
            "The AI trial room queue is currently full with high demand. "
            "Please try again in a few moments."
        )
    else:
        friendly_msg = "The AI try-on service is temporarily unavailable or busy. Please try again shortly."

    exc_type = type(exc).__name__
    technical_reason = f"{exc_type}: {error_str[:200]}"
    return friendly_msg, technical_reason


def expire_job_if_stale(job: TryonJob, db: Session) -> bool:
    """
    If an active job has been stuck beyond TRYON_STALE_TIMEOUT_SECONDS, mark it
    failed so the user sees a clear failure message and can retry.
    Returns True if the job was expired.
    """
    if job.status not in ACTIVE_JOB_STATUSES:
        return False

    ref_time = job.started_at or job.created_at
    if not ref_time:
        return False

    age_seconds = (datetime.utcnow() - ref_time).total_seconds()
    if age_seconds <= TRYON_STALE_TIMEOUT_SECONDS:
        return False

    job.status = "failed"
    job.completed_at = datetime.utcnow()
    job.error = (
        "The virtual try-on took too long and timed out. "
        "Please retry in a moment."
    )
    job.debug_error = f"StaleJobTimeout: exceeded {TRYON_STALE_TIMEOUT_SECONDS}s ({int(age_seconds)}s)"
    db.commit()
    db.refresh(job)
    return True


def run_tryon_inference(
    job_id: int,
    user_id: int,
    person_storage_key: str,
    garment_storage_key: Optional[str],
    garment_description: str,
    garment_static_path: Optional[str] = None,
):
    """
    Synchronous inference worker executed inside the open request (via threadpool)
    using gradio_client.submit() with an explicit TRYON_INFERENCE_TIMEOUT_SECONDS bound.
    Materializes private blobs in /tmp when running in Blob mode and cleans them up.
    Updates the database row to 'done' or 'failed' with timestamps.
    """
    db = SessionLocal()
    output_filepath = None
    hf_job = None
    try:
        job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
        if not job:
            return

        # Mark job as running
        job.status = "running"
        job.started_at = datetime.utcnow()
        db.commit()

        # Check for HF_TOKEN
        token = os.getenv("HF_TOKEN") or HF_TOKEN
        if not token or not token.strip():
            job.status = "failed"
            job.completed_at = datetime.utcnow()
            job.error = "Hugging Face access token (HF_TOKEN) is not configured."
            job.debug_error = "ConfigurationError: HF_TOKEN missing"
            db.commit()
            return

        from gradio_client import Client, handle_file

        client = Client(
            "yisol/IDM-VTON",
            token=token,
            httpx_kwargs={
                "timeout": httpx.Timeout(
                    connect=30.0,
                    read=float(TRYON_INFERENCE_TIMEOUT_SECONDS),
                    write=120.0,
                    pool=30.0,
                )
            },
        )

        # Materialize person & garment images (downloads to /tmp in Blob mode, cleaned up in finally)
        with materialize_for_processing("uploads", person_storage_key) as person_image_path:
            if garment_storage_key:
                with materialize_for_processing("garments", garment_storage_key) as garment_image_path:
                    hf_job = client.submit(
                        dict={
                            "background": handle_file(person_image_path),
                            "layers": [],
                            "composite": None,
                        },
                        garm_img=handle_file(garment_image_path),
                        garment_des=garment_description or "Clothing garment",
                        is_checked=True,
                        is_checked_crop=False,
                        denoise_steps=30,   # Space minimum is 20; 30 is the default
                        seed=42,
                        api_name="/tryon",
                    )
                    result = hf_job.result(timeout=TRYON_INFERENCE_TIMEOUT_SECONDS)
            else:
                hf_job = client.submit(
                    dict={
                        "background": handle_file(person_image_path),
                        "layers": [],
                        "composite": None,
                    },
                    garm_img=handle_file(garment_static_path),
                    garment_des=garment_description or "Clothing garment",
                    is_checked=True,
                    is_checked_crop=False,
                    denoise_steps=30,
                    seed=42,
                    api_name="/tryon",
                )
                result = hf_job.result(timeout=TRYON_INFERENCE_TIMEOUT_SECONDS)

        # Result handling: gradio_client returns a file path or a tuple/list of paths
        if isinstance(result, (tuple, list)) and len(result) > 0:
            output_filepath = result[0]
        elif isinstance(result, str):
            output_filepath = result

        if not output_filepath or not Path(output_filepath).exists():
            raise RuntimeError("Inference finished but no output image was generated.")

        output_bytes = Path(output_filepath).read_bytes()
        result_filename = f"{job_id}_{uuid.uuid4().hex}.png"
        save_private_bytes(
            "results",
            f"{user_id}/{result_filename}",
            output_bytes,
            content_type="image/png",
        )

        # Mark job completed successfully
        job.status = "done"
        job.result_file = result_filename
        job.error = None
        job.debug_error = None
        job.completed_at = datetime.utcnow()
        db.commit()

    except Exception as exc:
        if hf_job is not None:
            try:
                hf_job.cancel()
            except Exception:
                pass

        logger.exception(
            "Try-on job %d failed with %s", job_id, type(exc).__name__
        )

        friendly_msg, technical_reason = classify_hf_error(exc)

        job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.completed_at = datetime.utcnow()
            job.error = friendly_msg
            job.debug_error = technical_reason
            db.commit()
    finally:
        _cleanup_temp_output(output_filepath)
        db.close()


# -----------------------------------------------------------------------------
# API Endpoints
# -----------------------------------------------------------------------------
@router.post("", response_model=TryonJobResponse)
async def create_tryon_job(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Executes a virtual try-on job synchronously inside the open request
    (compatible with Vercel Hobby Fluid Compute maxDuration=300 without relying
    on BackgroundTasks surviving after response).
    - Checks result cache first.
    - Prevents duplicate work by returning any non-stale active job for the user.
    - Stores queued -> running -> done | failed state and timestamps in DB.
    """
    # 1. Validate that the user has photo_1 uploaded
    if not current_user.photo_1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please upload your body photo in slot 1 before trying on clothes.",
        )

    person_storage_key = f"{current_user.id}/{current_user.photo_1}"
    person_bytes = read_private_bytes("uploads", person_storage_key)
    if person_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your body photo in slot 1 was not found in storage. Please upload it again.",
        )

    # Validate the image is not corrupted (reject before it crashes the HF Space)
    try:
        from PIL import Image as PILImage
        PILImage.open(io.BytesIO(person_bytes)).verify()   # raises on truncated / corrupt files
    except Exception as img_err:
        logger.warning(
            "User %d photo_1 failed verification: %s — asking them to re-upload.",
            current_user.id, type(img_err).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Your saved body photo appears to be corrupted or incomplete. "
                "Please delete it in your profile and upload it again."
            ),
        )

    # 2. Extract product_id or uploaded garment file from JSON or multipart form
    product_id: Optional[int] = None
    uploaded_garment = None
    content_type = request.headers.get("content-type", "")

    if "multipart/form-data" in content_type:
        form = await request.form()
        pid_raw = form.get("product_id")
        if pid_raw:
            try:
                product_id = int(pid_raw)
            except (ValueError, TypeError):
                pass
        uploaded_garment = form.get("garment_file") or form.get("garment_image")
    else:
        # Assume JSON payload
        try:
            body = await request.json()
            if isinstance(body, dict):
                product_id = body.get("product_id")
        except Exception:
            pass

    if not product_id and not uploaded_garment:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Please provide a valid product_id or an uploaded garment image.",
        )

    product = None
    garment_storage_key: Optional[str] = None
    garment_static_path: Optional[str] = None
    garment_identifier = ""
    garment_description = "Garment"

    if product_id:
        product = db.query(Product).filter(Product.id == product_id).first()
        if not product:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Product with ID {product_id} not found.",
            )
        garment_identifier = product.image_url
        garment_description = f"{product.name}. {product.description or ''}".strip()

        # ---------------------------------------------------------------------
        # 3. Cache Check
        # If the same user, product and photo already has a done job, return it!
        # In Blob mode, avoid extra Blob API ops by trusting the DB state.
        # ---------------------------------------------------------------------
        cached_job = (
            db.query(TryonJob)
            .filter(
                TryonJob.user_id == current_user.id,
                TryonJob.product_id == product_id,
                TryonJob.photo_name == current_user.photo_1,
                TryonJob.status == "done",
            )
            .order_by(TryonJob.id.desc())
            .first()
        )

        if cached_job and cached_job.result_file:
            has_cached_file = (
                True
                if is_blob_enabled()
                else to_local_path("results", f"{current_user.id}/{cached_job.result_file}").exists()
            )
            if has_cached_file:
                return TryonJobResponse(
                    job_id=cached_job.id,
                    status="done",
                    message="Using cached try-on result.",
                    cached=True,
                    result_url=f"/tryon/{cached_job.id}/image",
                    created_at=cached_job.created_at,
                )

        # Prepare garment image (cache remote URL in Blob or local garments dir)
        if product.image_url.startswith("http://") or product.image_url.startswith("https://"):
            cached_filename = f"prod_{product.id}_{uuid.uuid5(uuid.NAMESPACE_URL, product.image_url).hex}.jpg"
            existing_garment = read_private_bytes("garments", cached_filename)
            if existing_garment is None:
                try:
                    req = urllib.request.Request(
                        product.image_url,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp:
                        garment_bytes = resp.read()
                    save_private_bytes(
                        "garments",
                        cached_filename,
                        garment_bytes,
                        content_type="image/jpeg",
                    )
                except Exception as exc:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to fetch product photo: {str(exc)}",
                    )
            garment_storage_key = cached_filename
        else:
            garment_static_path = str(BASE_DIR / product.image_url.lstrip("/"))

    elif uploaded_garment:
        # Validate MIME type, 4 MB limit, and Pillow readability before storing
        garment_ct = (getattr(uploaded_garment, "content_type", None) or "").lower().strip()
        if garment_ct not in ALLOWED_GARMENT_MIME_TYPES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported garment file type '{garment_ct}'. Only JPG, PNG, and WEBP images are allowed.",
            )

        content = await uploaded_garment.read()
        if len(content) > MAX_GARMENT_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Garment image exceeds maximum allowed size of 4 MB (received {len(content) / (1024 * 1024):.2f} MB).",
            )

        try:
            from PIL import Image as PILImage
            PILImage.open(io.BytesIO(content)).verify()
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="The uploaded garment image could not be read as a valid JPG, PNG, or WEBP image.",
            )

        ext = ALLOWED_GARMENT_MIME_TYPES[garment_ct]
        temp_garment_name = f"user_{current_user.id}_{uuid.uuid4().hex}{ext}"
        save_private_bytes("garments", temp_garment_name, content, content_type=garment_ct)
        garment_storage_key = temp_garment_name
        garment_identifier = temp_garment_name
        garment_description = "Custom uploaded garment"

    # 3b. Prevent duplicate active work: one active job per user
    active_jobs = (
        db.query(TryonJob)
        .filter(
            TryonJob.user_id == current_user.id,
            TryonJob.status.in_(ACTIVE_JOB_STATUSES),
        )
        .order_by(TryonJob.id.desc())
        .all()
    )
    for active_job in active_jobs:
        if not expire_job_if_stale(active_job, db):
            return TryonJobResponse(
                job_id=active_job.id,
                status=active_job.status,
                message="A virtual try-on job is already in progress.",
                cached=False,
                duplicate=True,
                result_url=f"/tryon/{active_job.id}/image",
                created_at=active_job.created_at,
                started_at=active_job.started_at,
                completed_at=active_job.completed_at,
            )

    # 4. Create new TryonJob row in database (status = 'queued')
    #    Guarded by partial unique index ix_tryon_jobs_one_active_per_user
    new_job = TryonJob(
        user_id=current_user.id,
        product_id=product.id if product else None,
        photo_name=current_user.photo_1,
        garment_file=garment_identifier,
        status="queued",
    )
    db.add(new_job)
    try:
        db.commit()
        db.refresh(new_job)
    except IntegrityError:
        db.rollback()
        existing = (
            db.query(TryonJob)
            .filter(
                TryonJob.user_id == current_user.id,
                TryonJob.status.in_(ACTIVE_JOB_STATUSES),
            )
            .order_by(TryonJob.id.desc())
            .first()
        )
        if existing and not expire_job_if_stale(existing, db):
            return TryonJobResponse(
                job_id=existing.id,
                status=existing.status,
                message="A virtual try-on job is already in progress.",
                cached=False,
                duplicate=True,
                result_url=f"/tryon/{existing.id}/image",
                created_at=existing.created_at,
                started_at=existing.started_at,
                completed_at=existing.completed_at,
            )
        # Existing job was stale and just expired; retry inserting once
        db.add(new_job)
        db.commit()
        db.refresh(new_job)

    # 5. Execute inference inside the open request on a worker thread (no BackgroundTasks)
    await run_in_threadpool(
        run_tryon_inference,
        job_id=new_job.id,
        user_id=current_user.id,
        person_storage_key=person_storage_key,
        garment_storage_key=garment_storage_key,
        garment_description=garment_description,
        garment_static_path=garment_static_path,
    )

    db.refresh(new_job)
    return TryonJobResponse(
        job_id=new_job.id,
        status=new_job.status,
        message=(
            "Virtual try-on completed successfully."
            if new_job.status == "done"
            else (new_job.error or "Virtual try-on failed.")
        ),
        cached=False,
        duplicate=False,
        result_url=f"/tryon/{new_job.id}/image" if new_job.status == "done" else None,
        error=new_job.error,
        debug_error=new_job.debug_error,
        created_at=new_job.created_at,
        started_at=new_job.started_at,
        completed_at=new_job.completed_at,
    )


@router.get("/latest", response_model=Optional[TryonStatusResponse])
def get_latest_tryon_job(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Return the authenticated user's most recent try-on job (DB-only, 0 Blob calls).
    Automatically expires stale active jobs past TRYON_STALE_TIMEOUT_SECONDS.
    """
    job = (
        db.query(TryonJob)
        .filter(TryonJob.user_id == current_user.id)
        .order_by(TryonJob.id.desc())
        .first()
    )
    if not job:
        return None
    expire_job_if_stale(job, db)
    return job


@router.get("/{job_id}", response_model=TryonStatusResponse)
def get_tryon_status(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Check the status of a try-on job (queued | running | done | failed).
    Reads strictly from DB (0 Blob calls) and expires stale jobs past timeout.
    Owner only.
    """
    job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Try-on job {job_id} not found.",
        )

    # Owner security check
    if job.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: you do not own this try-on job.",
        )

    expire_job_if_stale(job, db)
    return job


@router.get("/{job_id}/image")
def get_tryon_result_image(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Fetches the generated try-on result image.
    Strictly private to the job owner.
    """
    job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Try-on job {job_id} not found.",
        )

    # Owner security check
    if job.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access forbidden: you do not own this try-on result.",
        )

    if job.status in ACTIVE_JOB_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Try-on job is still {job.status}. Please wait for it to complete.",
        )

    if job.status == "failed":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Try-on job failed: {job.error or 'Inference error'}",
        )

    if not job.result_file:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No result file registered for this job.",
        )

    image_bytes = read_private_bytes("results", f"{current_user.id}/{job.result_file}")
    if image_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated result image file not found in storage.",
        )

    return Response(
        content=image_bytes,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="tryon_result_{job.id}.png"',
            "Cache-Control": "private, no-store",
        },
    )
