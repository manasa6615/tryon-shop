import logging
import os
import shutil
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
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

# Import database models, dependencies, and authentication
from auth import get_current_user
from db import Product, SessionLocal, TryonJob, User, get_db

# -----------------------------------------------------------------------------
# Configuration & Secret Loading
# -----------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# Project rule: HF_TOKEN read from backend/.env only. Never hardcode or print.
HF_TOKEN = os.getenv("HF_TOKEN")

UPLOADS_DIR = BASE_DIR / "uploads"
RESULTS_DIR = BASE_DIR / "results"
GARMENTS_DIR = UPLOADS_DIR / "garments"

UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)
GARMENTS_DIR.mkdir(parents=True, exist_ok=True)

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
def run_tryon_inference(
    job_id: int,
    user_id: int,
    person_image_path: str,
    garment_image_path: str,
    garment_description: str,
):
    """
    Background worker executed after FastAPI returns the job_id.
    Connects to Hugging Face Space 'yisol/IDM-VTON' using gradio_client.
    Updates the database row to 'done' or 'failed'.
    """
    # Create an independent database session for background task
    db = SessionLocal()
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

        # Call predict with required IDM-VTON parameters.
        # denoise_steps minimum accepted by the Space is 20; use 30 (the Space default).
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

        # Result handling: gradio_client returns a file path or a tuple/list of paths
        output_filepath = None
        if isinstance(result, (tuple, list)) and len(result) > 0:
            output_filepath = result[0]
        elif isinstance(result, str):
            output_filepath = result

        if not output_filepath or not Path(output_filepath).exists():
            raise RuntimeError("Inference finished but no output image was generated.")

        # Ensure user results directory exists: results/<user_id>/
        user_results_dir = RESULTS_DIR / str(user_id)
        user_results_dir.mkdir(parents=True, exist_ok=True)

        # Save output image with unique filename
        result_filename = f"{job_id}_{uuid.uuid4().hex}.png"
        target_path = user_results_dir / result_filename
        shutil.copyfile(output_filepath, target_path)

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

    # Validate that photo_1 exists on disk and is a readable image
    person_path = UPLOADS_DIR / str(current_user.id) / current_user.photo_1
    if not person_path.exists():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Your body photo in slot 1 was not found on disk. Please upload it again.",
        )

    # Validate the image is not corrupted (reject before it crashes the HF Space)
    try:
        from PIL import Image as PILImage
        with PILImage.open(person_path) as im:
            im.verify()   # raises on truncated / corrupt files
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
    garment_local_path = None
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
            cached_path = RESULTS_DIR / str(current_user.id) / cached_job.result_file
            if cached_path.exists():
                return TryonJobResponse(
                    job_id=cached_job.id,
                    status="done",
                    message="Using cached try-on result.",
                    cached=True,
                    result_url=f"/tryon/{cached_job.id}/image",
                    created_at=cached_job.created_at,
                )

        # Prepare garment local image (download remote URL if needed)
        if product.image_url.startswith("http://") or product.image_url.startswith("https://"):
            cached_filename = f"prod_{product.id}_{uuid.uuid5(uuid.NAMESPACE_URL, product.image_url).hex}.jpg"
            target_cached = GARMENTS_DIR / cached_filename
            if not target_cached.exists():
                try:
                    req = urllib.request.Request(
                        product.image_url,
                        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
                    )
                    with urllib.request.urlopen(req, timeout=15) as resp, open(target_cached, "wb") as out_f:
                        shutil.copyfileobj(resp, out_f)
                except Exception as exc:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=f"Failed to fetch product photo: {str(exc)}",
                    )
            garment_local_path = str(target_cached)
        else:
            garment_local_path = str(BASE_DIR / product.image_url.lstrip("/"))

    elif uploaded_garment:
        # Save custom uploaded garment
        content = await uploaded_garment.read()
        ext = Path(uploaded_garment.filename or "garment.jpg").suffix.lower() or ".jpg"
        temp_garment_name = f"user_{current_user.id}_{uuid.uuid4().hex}{ext}"
        target_garment_path = GARMENTS_DIR / temp_garment_name
        with open(target_garment_path, "wb") as f:
            f.write(content)
        garment_local_path = str(target_garment_path)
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
        person_image_path=str(person_path),
        garment_image_path=garment_local_path,
        garment_description=garment_description,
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

    image_path = RESULTS_DIR / str(current_user.id) / job.result_file
    if not image_path.exists() or not image_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Generated result image file not found on disk.",
        )

    return FileResponse(
        path=image_path,
        media_type="image/png",
        filename=f"tryon_result_{job.id}.png",
    )
