"""
Storage abstraction supporting:
1. Vercel Blob (private store) when BLOB_READ_WRITE_TOKEN (or Vercel OIDC + BLOB_STORE_ID) is set.
2. Local filesystem fallback (backend/uploads & backend/results) for local development.

Security & Vercel rules:
- Never returns or exposes public Blob URLs; all private assets are read server-side
  after JWT authentication & ownership checks.
- Never writes into the project directory when running in Blob mode (Vercel's filesystem
  is read-only outside /tmp); temporary processing files are created in /tmp and
  deleted immediately after use.
"""

from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import tempfile
from typing import Iterator, Literal, Optional, Sequence, Tuple

BASE_DIR = Path(__file__).resolve().parent
LOCAL_ROOTS = {
    "uploads": BASE_DIR / "uploads",
    "results": BASE_DIR / "results",
    "garments": BASE_DIR / "uploads" / "garments",
}

StorageCategory = Literal["uploads", "results", "garments"]


def is_blob_enabled() -> bool:
    """Return True when Vercel Blob credentials are configured in environment."""
    if (os.getenv("BLOB_READ_WRITE_TOKEN") or "").strip():
        return True
    if (os.getenv("VERCEL_BLOB_READ_WRITE_TOKEN") or "").strip():
        return True
    if (os.getenv("VERCEL_OIDC_TOKEN") or "").strip() and (os.getenv("BLOB_STORE_ID") or "").strip():
        return True
    return False


def _sanitize_relative_key(relative_key: str) -> str:
    """Normalize a relative key and block path traversal."""
    cleaned = relative_key.replace("\\", "/").lstrip("/")
    parts = [part for part in cleaned.split("/") if part and part != "."]
    if not parts or any(part == ".." for part in parts):
        raise ValueError(f"Invalid storage key: {relative_key}")
    return "/".join(parts)


def to_blob_pathname(category: StorageCategory, relative_key: str) -> str:
    """Map logical (category, relative_key) to a canonical private Blob pathname."""
    safe_rel = _sanitize_relative_key(relative_key)
    return f"{category}/{safe_rel}"


def to_local_path(category: StorageCategory, relative_key: str) -> Path:
    """Map logical (category, relative_key) to a local filesystem Path."""
    safe_rel = _sanitize_relative_key(relative_key)
    root = LOCAL_ROOTS[category].resolve()
    target = (root / safe_rel).resolve()
    if root != target and root not in target.parents:
        raise ValueError(f"Path traversal blocked for key: {relative_key}")
    return target


def save_private_bytes(
    category: StorageCategory,
    relative_key: str,
    data: bytes,
    content_type: Optional[str] = None,
) -> str:
    """
    Persist bytes privately in Vercel Blob (if enabled) or local filesystem.
    Returns the internal Blob pathname or relative key (never a public URL).
    """
    pathname = to_blob_pathname(category, relative_key)
    if is_blob_enabled():
        from vercel.blob import sync as blob_sync

        blob_sync.put_blob(
            pathname,
            data,
            access="private",
            content_type=content_type,
            add_random_suffix=False,
            allow_overwrite=True,
        )
        return pathname

    local_path = to_local_path(category, relative_key)
    local_path.parent.mkdir(parents=True, exist_ok=True)
    with open(local_path, "wb") as handle:
        handle.write(data)
    return str(local_path)


def read_private_bytes(category: StorageCategory, relative_key: str) -> Optional[bytes]:
    """
    Read private bytes from Vercel Blob or local filesystem.
    Returns None if the object does not exist.
    """
    if is_blob_enabled():
        from vercel.blob import BlobNotFoundError, sync as blob_sync

        pathname = to_blob_pathname(category, relative_key)
        try:
            result = blob_sync.get_blob(pathname, access="private")
            return result.body
        except BlobNotFoundError:
            return None

    local_path = to_local_path(category, relative_key)
    if not local_path.exists() or not local_path.is_file():
        return None
    return local_path.read_bytes()


def delete_private_keys(items: Sequence[Tuple[StorageCategory, str]]) -> None:
    """Delete one or more private objects from Vercel Blob or local filesystem."""
    if not items:
        return

    if is_blob_enabled():
        from vercel.blob import BlobNotFoundError, sync as blob_sync

        pathnames = [to_blob_pathname(cat, key) for cat, key in items if key]
        if not pathnames:
            return
        try:
            blob_sync.delete_blob(pathnames)
        except BlobNotFoundError:
            pass
        return

    for cat, key in items:
        if not key:
            continue
        local_path = to_local_path(cat, key)
        if local_path.exists() and local_path.is_file():
            try:
                local_path.unlink()
            except OSError:
                pass


def delete_local_user_uploads_dir(user_id: int) -> None:
    """In local mode, remove empty/deleted user upload folder cleanly."""
    if is_blob_enabled():
        return
    user_dir = LOCAL_ROOTS["uploads"] / str(user_id)
    if user_dir.exists() and user_dir.is_dir():
        try:
            shutil.rmtree(user_dir)
        except OSError:
            pass


@contextmanager
def materialize_for_processing(
    category: StorageCategory,
    relative_key: str,
    suffix: Optional[str] = None,
) -> Iterator[str]:
    """
    Yield a local file path suitable for libraries like gradio_client.handle_file().
    - Local mode: yields the existing file path without deleting it.
    - Blob mode: downloads private blob into /tmp (system tempdir) and deletes the
      temporary file in `finally`.
    """
    if not is_blob_enabled():
        local_path = to_local_path(category, relative_key)
        if not local_path.exists() or not local_path.is_file():
            raise FileNotFoundError(f"Local file not found: {relative_key}")
        yield str(local_path)
        return

    data = read_private_bytes(category, relative_key)
    if data is None:
        raise FileNotFoundError(f"Private blob not found: {to_blob_pathname(category, relative_key)}")

    ext = suffix or Path(relative_key).suffix or ".bin"
    fd, tmp_path = tempfile.mkstemp(prefix="tryon_", suffix=ext)
    try:
        with os.fdopen(fd, "wb") as tmp_file:
            tmp_file.write(data)
        yield tmp_path
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
