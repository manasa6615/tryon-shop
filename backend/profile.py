import io
from pathlib import Path
from typing import Optional
import uuid

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from auth import get_current_user, UserResponse
from db import User, get_db
from storage import (
    delete_local_user_uploads_dir,
    delete_private_keys,
    read_private_bytes,
    save_private_bytes,
)

router = APIRouter(prefix="/profile", tags=["Profile"])

# 4 MB file size limit to stay comfortably under Vercel's ~4.5 MB request body cap
MAX_PHOTO_SIZE_BYTES = 4 * 1024 * 1024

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
    file: UploadFile = File(..., description="JPG, PNG, or WEBP image up to 4 MB"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload a private body photo into slot 1, 2, or 3.
    - Requires photo_consent to be True prior to upload.
    - Validates file format (JPG, PNG, WEBP) and max 4 MB size.
    - Saves the file in private Vercel Blob storage (or local uploads/<user_id>/ fallback).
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

    # 3. Read content and enforce 4 MB size limit
    contents = await file.read()
    if len(contents) > MAX_PHOTO_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of 4 MB (received {len(contents) / (1024 * 1024):.2f} MB).",
        )

    # 4. Validate the bytes are a real, readable image using Pillow
    try:
        from PIL import Image as PILImage
        PILImage.open(io.BytesIO(contents)).verify()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file could not be read as a valid image. Please try again with a clear JPG, PNG, or WEBP photo.",
        )

    # 5. Save new private photo first, then delete previous photo in this slot
    extension = ALLOWED_MIME_TYPES[content_type]
    random_filename = f"{uuid.uuid4().hex}{extension}"
    slot_field = f"photo_{slot}"
    old_filename = getattr(current_user, slot_field)

    save_private_bytes(
        "uploads",
        f"{current_user.id}/{random_filename}",
        contents,
        content_type=content_type,
    )

    if old_filename:
        delete_private_keys([("uploads", f"{current_user.id}/{old_filename}")])

    # 6. Update database record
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
    Never exposes a public Blob URL.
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

    image_bytes = read_private_bytes("uploads", f"{current_user.id}/{filename}")
    if image_bytes is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Photo file for slot {slot} not found in storage",
        )

    suffix = Path(filename).suffix.lower()
    media_type_map = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }
    media_type = media_type_map.get(suffix, "application/octet-stream")

    return Response(
        content=image_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="photo_{slot}{suffix}"',
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/photos")
def delete_photos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Deletes all uploaded body photo files from storage for the current user,
    and clears photo fields in database.
    """
    keys_to_delete = [
        ("uploads", f"{current_user.id}/{fname}")
        for fname in (current_user.photo_1, current_user.photo_2, current_user.photo_3)
        if fname
    ]
    delete_private_keys(keys_to_delete)
    delete_local_user_uploads_dir(current_user.id)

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
