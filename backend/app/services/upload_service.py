import uuid
from pathlib import Path

from fastapi import UploadFile, HTTPException

from app.config.settings import settings

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}


def _upload_dir() -> Path:
    base = Path(settings.UPLOAD_DIR if settings.UPLOAD_DIR else "uploads")
    return base


def _validate(upload: UploadFile) -> str:
    filename = upload.filename or ""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or 'none'}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
        )
    if upload.size is not None and upload.size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB",
        )
    return ext


def _validate_magic_bytes(header: bytes, ext: str) -> bool:
    """Verify uploaded file content matches the declared extension."""
    if not header:
        return False
    if ext == ".pdf":
        return header.lstrip()[:5] == b"%PDF-"
    if ext == ".docx":
        return header[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")
    if ext in (".txt", ".md"):
        return b"\x00" not in header
    return False


class UploadService:
    async def save(self, upload: UploadFile, org_id: str) -> tuple[Path, str]:
        ext = _validate(upload)
        org_dir = _upload_dir() / org_id
        org_dir.mkdir(parents=True, exist_ok=True)
        dest = org_dir / f"{uuid.uuid4().hex}{ext}"

        size = 0
        header_checked = False
        with dest.open("wb") as out:
            while chunk := await upload.read(1024 * 1024):
                if not header_checked:
                    header_checked = True
                    if not _validate_magic_bytes(chunk[:4096], ext):
                        out.close()
                        dest.unlink(missing_ok=True)
                        raise HTTPException(
                            status_code=400,
                            detail=f"File content does not match declared '{ext}' format",
                        )
                size += len(chunk)
                if size > settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024:
                    out.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(
                        status_code=413,
                        detail=f"File exceeds maximum size of {settings.MAX_UPLOAD_SIZE_MB} MB",
                    )
                out.write(chunk)
        if not header_checked:
            dest.unlink(missing_ok=True)
            raise HTTPException(status_code=422, detail="Uploaded file is empty")
        return dest, ext


upload_service = UploadService()
