import os
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import get_current_user, UserResponse
from db import User, get_db

router = APIRouter(prefix="/profile", tags=["Profile"])

BASE_DIR = Path(__file__).resolve().parent
UPLOADS_DIR = BASE_DIR / "uploads"
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

# 8 MB file size limit in bytes
MAX_PHOTO_SIZE_BYTES = 8 * 1024 * 1024

ALLOWED_MIME_TYPES = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


# -----------------------------------------------------------------------------
# Pydantic Schemas
# -----------------------------------------------------------------------------
class ProfileUpdateRequest(BaseModel):
    height_cm: Optional[float] = Field(None, ge=50, le=280, description="Height in centimeters")
    chest_cm: Optional[float] = Field(None, ge=30, le=200, description="Chest circumference in cm")
    waist_cm: Optional[float] = Field(None, ge=30, le=200, description="Waist circumference in cm")
    hips_cm: Optional[float] = Field(None, ge=30, le=200, description="Hips circumference in cm")
    shoulder_cm: Optional[float] = Field(None, ge=20, le=100, description="Shoulder width in cm")
    photo_consent: Optional[bool] = Field(
        None,
        description="Explicit user consent to store and process body photos for virtual try-on",
    )


# -----------------------------------------------------------------------------
# Profile Routes
# -----------------------------------------------------------------------------
@router.get("", response_model=UserResponse)
def get_profile(current_user: User = Depends(get_current_user)):
    """
    Returns the authenticated user's private profile, measurements, and photo references.
    """
    return current_user


@router.put("", response_model=UserResponse)
def update_profile(
    update_data: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Update body measurements (optional) and photo consent status.
    """
    if update_data.height_cm is not None:
        current_user.height_cm = update_data.height_cm
    if update_data.chest_cm is not None:
        current_user.chest_cm = update_data.chest_cm
    if update_data.waist_cm is not None:
        current_user.waist_cm = update_data.waist_cm
    if update_data.hips_cm is not None:
        current_user.hips_cm = update_data.hips_cm
    if update_data.shoulder_cm is not None:
        current_user.shoulder_cm = update_data.shoulder_cm
    if update_data.photo_consent is not None:
        current_user.photo_consent = update_data.photo_consent

    db.commit()
    db.refresh(current_user)
    return current_user


@router.post("/photo", response_model=UserResponse)
async def upload_photo(
    slot: int = Query(..., ge=1, le=3, description="Photo slot index: 1, 2, or 3"),
    file: UploadFile = File(..., description="JPG, PNG, or WEBP image up to 8 MB"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload a private body photo into slot 1, 2, or 3.
    - Requires photo_consent to be True prior to upload.
    - Validates file format (JPG, PNG, WEBP) and max 8 MB size.
    - Saves the file in uploads/<user_id>/ with a randomized filename.
    """
    # 1. Project rule: Refuse photo upload until photo_consent is true
    if not current_user.photo_consent:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Photo consent must be granted before uploading body photos. Update photo_consent to true first.",
        )

    # 2. Validate MIME type
    content_type = (file.content_type or "").lower().strip()
    if content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '{content_type}'. Only JPG, PNG, and WEBP images are allowed.",
        )

    # 3. Read content and enforce 8 MB size limit
    contents = await file.read()
    if len(contents) > MAX_PHOTO_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of 8 MB (received {len(contents) / (1024 * 1024):.2f} MB).",
        )

    # 4. Prepare user directory: uploads/<user_id>/
    user_upload_dir = UPLOADS_DIR / str(current_user.id)
    user_upload_dir.mkdir(parents=True, exist_ok=True)

    # Determine extension and random unique filename
    extension = ALLOWED_MIME_TYPES[content_type]
    random_filename = f"{uuid.uuid4().hex}{extension}"
    target_filepath = user_upload_dir / random_filename

    # 5. Remove previous photo in this slot if one existed
    slot_field = f"photo_{slot}"
    old_filename = getattr(current_user, slot_field)
    if old_filename:
        old_filepath = user_upload_dir / old_filename
        if old_filepath.exists() and old_filepath.is_file():
            try:
                old_filepath.unlink()
            except OSError:
                pass

    # 6. Validate the bytes are a real, readable image using Pillow
    #    This catches truncated uploads before they reach disk (or the HF Space).
    try:
        import io
        from PIL import Image as PILImage
        PILImage.open(io.BytesIO(contents)).verify()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file could not be read as a valid image. Please try again with a clear JPG, PNG, or WEBP photo.",
        )

    # 7. Write file to disk
    with open(target_filepath, "wb") as f:
        f.write(contents)

    # 8. Update database record
    setattr(current_user, slot_field, random_filename)
    db.commit()
    db.refresh(current_user)

    return current_user


@router.get("/photo/{slot}")
def get_photo(
    slot: int,
    current_user: User = Depends(get_current_user),
):
    """
    Returns the user's private body photo strictly to its authenticated owner.
    Uploads are never served as public static files to protect user privacy.
    """
    if slot not in (1, 2, 3):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Slot must be 1, 2, or 3",
        )

    slot_field = f"photo_{slot}"
    filename = getattr(current_user, slot_field)
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No photo found in slot {slot}",
        )

    photo_path = UPLOADS_DIR / str(current_user.id) / filename
    if not photo_path.exists() or not photo_path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Photo file for slot {slot} not found on server disk",
        )

    # Determine media type based on extension
    suffix = photo_path.suffix.lower()
    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    media_type = media_type_map.get(suffix, "application/octet-stream")

    return FileResponse(
        path=photo_path,
        media_type=media_type,
        filename=f"photo_{slot}{suffix}",
    )


@router.delete("/photos")
def delete_photos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Deletes all uploaded body photo files from disk for the current user,
    removes the user upload folder if empty, and clears photo fields in database.
    """
    user_upload_dir = UPLOADS_DIR / str(current_user.id)
    if user_upload_dir.exists() and user_upload_dir.is_dir():
        try:
            shutil.rmtree(user_upload_dir)
        except OSError:
            pass

    # Clear fields in database
    current_user.photo_1 = None
    current_user.photo_2 = None
    current_user.photo_3 = None

    db.commit()
    db.refresh(current_user)

    return {
        "detail": "All private body photos successfully deleted and database fields cleared.",
        "user_id": current_user.id,
    }
