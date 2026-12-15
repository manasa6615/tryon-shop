import io
import logging
import os
import tempfile
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import httpx

# Module-level logger.  FastAPI / uvicorn will capture this via the root logger.
# We NEVER log HF_TOKEN or other secrets here.
logger = logging.getLogger("tryon")

from dotenv import load_dotenv
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    HTTPException,
    Request,
    status,
)
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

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

router = APIRouter(prefix="/tryon", tags=["Virtual Try-On"])


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------
class TryonJobResponse(BaseModel):
    job_id: int
    status: str
    message: str
    cached: bool = False
    result_url: Optional[str] = None
    created_at: Optional[datetime] = None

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


def run_tryon_inference(
    job_id: int,
    user_id: int,
    person_storage_key: str,
    garment_storage_key: Optional[str],
    garment_description: str,
    garment_static_path: Optional[str] = None,
):
    """
    Background worker executed after FastAPI returns the job_id.
    Connects to Hugging Face Space 'yisol/IDM-VTON' using gradio_client.
    Materializes private blobs in /tmp when running in Blob mode and cleans them up.
    Updates the database row to 'done' or 'failed'.
    """
    # Create an independent database session for background task
    db = SessionLocal()
    output_filepath = None
    try:
        job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
        if not job:
            return

        # Mark job as running
        job.status = "running"
        db.commit()

        # Check for HF_TOKEN
        if not HF_TOKEN or not HF_TOKEN.strip():
            job.status = "failed"
            job.error = "Hugging Face access token (HF_TOKEN) is not configured in backend/.env."
            db.commit()
            return

        # Dynamically import gradio_client Client and handle_file
        from gradio_client import Client, handle_file

        # Initialize Gradio client targeting IDM-VTON space with token
        # gradio_client 2.x uses `token=` (not `hf_token=`)
        client = Client(
            "yisol/IDM-VTON",
            token=HF_TOKEN,
            httpx_kwargs={
                "timeout": httpx.Timeout(
                    connect=30.0,
                    read=None,
                    write=300.0,
                    pool=30.0,
                )
            },
        )

        # Materialize person & garment images (downloads to /tmp in Blob mode, cleaned up in finally)
        with materialize_for_processing("uploads", person_storage_key) as person_image_path:
            if garment_storage_key:
                with materialize_for_processing("garments", garment_storage_key) as garment_image_path:
                    result = client.predict(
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
            else:
                result = client.predict(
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
        db.commit()

    except Exception as exc:
        # ── Full traceback to the terminal (uvicorn log) so developers can debug ──
        # logging.exception() includes the complete stack trace automatically.
        # HF_TOKEN is NEVER referenced or formatted into this message.
        logger.exception(
            "Try-on job %d failed with %s", job_id, type(exc).__name__
        )

        # ── Friendly message for the end-user ──
        error_str = str(exc)
        if "quota" in error_str.lower() or "busy" in error_str.lower() or "queue" in error_str.lower():
            friendly_msg = "The AI trial room is currently busy with high demand. Please try again in a few moments."
        else:
            friendly_msg = "The AI try-on service is temporarily unavailable or busy. Please try again shortly."

        # ── Short technical reason stored for debugging via debug_error ──
        # Format: "ExceptionType: first 200 chars of message"
        # Deliberately capped at 200 chars so secrets cannot leak through a
        # very long error message that might embed tokens.
        exc_type = type(exc).__name__
        exc_excerpt = error_str[:200]
        technical_reason = f"{exc_type}: {exc_excerpt}"

        job = db.query(TryonJob).filter(TryonJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error = friendly_msg        # shown to the user in the UI
            job.debug_error = technical_reason  # visible in GET /tryon/{id} as debug_error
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
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Submits a virtual try-on job.
    - Uses the logged-in user's private body photo (photo_1).
    - Checks cache: if the same user, product, and photo_1 has a completed job, returns it directly.
    - Otherwise creates a pending job and queues execution via FastAPI BackgroundTasks.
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

    # 4. Create new TryonJob row in database
    new_job = TryonJob(
        user_id=current_user.id,
        product_id=product.id if product else None,
        photo_name=current_user.photo_1,
        garment_file=garment_identifier,
        status="pending",
    )
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    # 5. Dispatch background task
    background_tasks.add_task(
        run_tryon_inference,
        job_id=new_job.id,
        user_id=current_user.id,
        person_storage_key=person_storage_key,
        garment_storage_key=garment_storage_key,
        garment_description=garment_description,
        garment_static_path=garment_static_path,
    )

    return TryonJobResponse(
        job_id=new_job.id,
        status="pending",
        message="Virtual try-on job has been queued and is processing in the background.",
        cached=False,
        result_url=f"/tryon/{new_job.id}/image",
        created_at=new_job.created_at,
    )


@router.get("/{job_id}", response_model=TryonStatusResponse)
def get_tryon_status(
    job_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Check the status of a try-on job (pending | running | done | failed).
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

    if job.status == "pending" or job.status == "running":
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
