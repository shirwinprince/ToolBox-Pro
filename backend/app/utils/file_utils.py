import mimetypes
import re
import shutil
import time
import uuid
import zipfile
from pathlib import Path
from typing import Iterable, Optional, Set, Tuple
from urllib.parse import quote

from fastapi import HTTPException, UploadFile
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from app.config import get_settings


ALLOWED_IMAGE_EXTENSIONS: Set[str] = {
    ".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff", ".tif", ".gif"
}
ALLOWED_PDF_EXTENSIONS: Set[str] = {".pdf"}
ALLOWED_WORD_EXTENSIONS: Set[str] = {".docx", ".doc"}
ALLOWED_EXCEL_EXTENSIONS: Set[str] = {".xlsx", ".xls", ".csv"}
ALLOWED_PPT_EXTENSIONS: Set[str] = {".pptx", ".ppt"}
ALLOWED_TXT_EXTENSIONS: Set[str] = {".txt", ".md", ".log", ".csv", ".json"}
ALLOWED_ZIP_EXTENSIONS: Set[str] = {".zip"}
ALLOWED_DOCUMENT_EXTENSIONS: Set[str] = (
    ALLOWED_WORD_EXTENSIONS | ALLOWED_EXCEL_EXTENSIONS | ALLOWED_PPT_EXTENSIONS | ALLOWED_TXT_EXTENSIONS
)

IMAGE_MIME_PREFIXES = ("image/",)
MIME_MAP = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/zip",
        "application/octet-stream",
    },
    ".doc": {"application/msword", "application/octet-stream"},
    ".xlsx": {
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "application/zip",
        "application/octet-stream",
    },
    ".xls": {"application/vnd.ms-excel", "application/octet-stream"},
    ".pptx": {
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        "application/zip",
        "application/octet-stream",
    },
    ".ppt": {"application/vnd.ms-powerpoint", "application/octet-stream"},
    ".csv": {"text/csv", "application/vnd.ms-excel", "text/plain", "application/octet-stream"},
    ".txt": {"text/plain", "text/markdown", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
    ".log": {"text/plain", "application/octet-stream"},
    ".json": {"application/json", "text/plain", "application/octet-stream"},
    ".zip": {"application/zip", "application/x-zip-compressed", "application/octet-stream"},
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
CHUNK_SIZE = 1024 * 1024  # 1 MB


def sanitize_filename(filename: Optional[str], fallback: str = "file") -> str:
    if not filename:
        return fallback
    name = Path(filename).name
    name = SAFE_FILENAME_RE.sub("_", name).strip("._")
    if not name:
        return fallback
    if len(name) > 120:
        stem = Path(name).stem[:100]
        ext = Path(name).suffix[:15]
        name = f"{stem}{ext}"
    return name


def get_stem(filename: Optional[str], fallback: str = "output") -> str:
    clean = sanitize_filename(filename, fallback)
    return Path(clean).stem or fallback


def validate_file_extension(
    filename: Optional[str],
    allowed_extensions: Set[str],
    content_type: Optional[str] = None,
) -> str:
    if not filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    ext = Path(filename).suffix.lower()
    if ext not in allowed_extensions:
        allowed_str = ", ".join(sorted(allowed_extensions))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or 'none'}'. Allowed types: {allowed_str}",
        )
    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if ct and ct != "application/octet-stream":
            if ext in ALLOWED_IMAGE_EXTENSIONS:
                if not ct.startswith(IMAGE_MIME_PREFIXES) and ct not in {"application/octet-stream"}:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Invalid MIME type '{ct}' for image file '{ext}'.",
                    )
            elif ext in MIME_MAP and ct not in MIME_MAP[ext]:
                raise HTTPException(
                    status_code=400,
                    detail=f"Invalid MIME type '{ct}' for file extension '{ext}'.",
                )
    return ext


def detect_mime_by_magic(data: bytes, filename: str = "") -> Tuple[str, str]:
    """Return (mime_type, format_label) using magic bytes with extension fallback."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png", "PNG Image"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg", "JPEG Image"
    if data.startswith(b"GIF87a") or data.startswith(b"GIF89a"):
        return "image/gif", "GIF Image"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp", "WebP Image"
    if data.startswith(b"BM"):
        return "image/bmp", "BMP Image"
    if data.startswith(b"II*\x00") or data.startswith(b"MM\x00*"):
        return "image/tiff", "TIFF Image"
    if data.startswith(b"%PDF-"):
        return "application/pdf", "PDF Document"
    if data.startswith(b"PK\x03\x04") or data.startswith(b"PK\x05\x06"):
        ext = Path(filename).suffix.lower()
        if ext == ".docx":
            return (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "Word Document (DOCX)",
            )
        if ext == ".xlsx":
            return (
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                "Excel Workbook (XLSX)",
            )
        if ext == ".pptx":
            return (
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
                "PowerPoint Presentation (PPTX)",
            )
        return "application/zip", "ZIP Archive"
    if data.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"):
        return "application/x-ole-storage", "Legacy Office Document (OLE)"
    if data.startswith(b"\x1f\x8b"):
        return "application/gzip", "GZIP Archive"
    if data.startswith(b"Rar!\x1a\x07"):
        return "application/vnd.rar", "RAR Archive"
    if data.startswith(b"7z\xbc\xaf\x27\x1c"):
        return "application/x-7z-compressed", "7-Zip Archive"
    if data.startswith(b"ID3") or data.startswith(b"\xff\xfb"):
        return "audio/mpeg", "MP3 Audio"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        return "audio/wav", "WAV Audio"
    if len(data) >= 8 and data[4:8] == b"ftyp":
        return "video/mp4", "MP4 Video"
    guessed, _ = mimetypes.guess_type(filename)
    if guessed:
        return guessed, guessed
    try:
        data[:1024].decode("utf-8")
        return "text/plain", "Plain Text"
    except UnicodeDecodeError:
        return "application/octet-stream", "Binary File"


def make_temp_path(suffix: str = "", prefix: str = "tb_") -> Path:
    settings = get_settings()
    if suffix and not suffix.startswith("."):
        suffix = f".{suffix}"
    filename = f"{prefix}{uuid.uuid4().hex}{suffix}"
    return settings.temp_path / filename


def make_temp_dir(prefix: str = "tbdir_") -> Path:
    settings = get_settings()
    d = settings.temp_path / f"{prefix}{uuid.uuid4().hex}"
    d.mkdir(parents=True, exist_ok=True)
    return d


async def save_upload_file(
    upload: UploadFile,
    allowed_extensions: Optional[Set[str]] = None,
    max_bytes: Optional[int] = None,
) -> Tuple[Path, str, int]:
    """Validate and stream an uploaded file to a unique temp path.

    Returns (temp_path, sanitized_original_name, size_bytes).
    """
    settings = get_settings()
    limit = max_bytes if max_bytes is not None else settings.max_file_size_bytes

    original_name = sanitize_filename(upload.filename, "upload")
    ext = Path(original_name).suffix.lower()
    if allowed_extensions is not None:
        ext = validate_file_extension(upload.filename, allowed_extensions, upload.content_type)

    dest = make_temp_path(suffix=ext)
    total = 0
    try:
        with dest.open("wb") as f:
            while True:
                chunk = await upload.read(CHUNK_SIZE)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise HTTPException(
                        status_code=413,
                        detail=f"File '{original_name}' exceeds maximum allowed size of {limit // (1024 * 1024)} MB.",
                    )
                f.write(chunk)
    except HTTPException:
        cleanup_paths([dest])
        raise
    except Exception as exc:
        cleanup_paths([dest])
        raise HTTPException(status_code=500, detail=f"Failed to read uploaded file: {exc}") from exc
    finally:
        await upload.close()

    if total == 0:
        cleanup_paths([dest])
        raise HTTPException(status_code=400, detail=f"Uploaded file '{original_name}' is empty.")

    return dest, original_name, total


def cleanup_paths(paths: Iterable[Path]) -> None:
    for p in paths:
        try:
            if p is None:
                continue
            path = Path(p)
            if path.is_dir():
                shutil.rmtree(path, ignore_errors=True)
            elif path.exists():
                path.unlink(missing_ok=True)
        except Exception:
            pass


def cleanup_old_temp_files() -> int:
    settings = get_settings()
    cutoff = time.time() - settings.temp_file_ttl_seconds
    removed = 0
    for entry in settings.temp_path.iterdir():
        if entry.name == ".gitkeep":
            continue
        try:
            if entry.stat().st_mtime < cutoff:
                if entry.is_dir():
                    shutil.rmtree(entry, ignore_errors=True)
                else:
                    entry.unlink(missing_ok=True)
                removed += 1
        except Exception:
            pass
    return removed


def make_download_response(
    file_path: Path,
    download_name: str,
    media_type: str,
    cleanup: Optional[Iterable[Path]] = None,
    extra_headers: Optional[dict] = None,
) -> FileResponse:
    to_clean = [file_path]
    if cleanup:
        to_clean.extend(cleanup)

    safe_ascii = sanitize_filename(download_name, "download")
    encoded = quote(safe_ascii)
    headers = {
        "Content-Disposition": f"attachment; filename=\"{safe_ascii}\"; filename*=UTF-8''{encoded}",
        "X-Filename": safe_ascii,
    }
    if extra_headers:
        for k, v in extra_headers.items():
            headers[str(k)] = str(v)

    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=safe_ascii,
        headers=headers,
        background=BackgroundTask(cleanup_paths, to_clean),
    )


def safe_extract_zip_check(zip_path: Path) -> zipfile.ZipFile:
    settings = get_settings()
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except zipfile.BadZipFile as exc:
        raise HTTPException(status_code=400, detail="Invalid or corrupted ZIP archive.") from exc

    infos = zf.infolist()
    if len(infos) > settings.max_zip_files:
        zf.close()
        raise HTTPException(
            status_code=400,
            detail=f"ZIP archive contains too many entries ({len(infos)} > {settings.max_zip_files}).",
        )

    total_uncompressed = 0
    for info in infos:
        name = info.filename.replace("\\", "/")
        if name.startswith("/") or ".." in Path(name).parts or ":" in name.split("/")[0]:
            zf.close()
            raise HTTPException(status_code=400, detail="ZIP archive contains unsafe file paths.")
        total_uncompressed += max(0, info.file_size)
        if total_uncompressed > settings.max_zip_uncompressed_bytes:
            zf.close()
            raise HTTPException(
                status_code=400,
                detail=f"ZIP uncompressed size exceeds limit of {settings.max_zip_uncompressed_mb} MB.",
            )
    return zf
