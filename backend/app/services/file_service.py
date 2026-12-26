import base64
import hashlib
import io
import json
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

from fastapi import HTTPException

from app.utils.file_utils import (
    detect_mime_by_magic,
    make_temp_path,
    safe_extract_zip_check,
    sanitize_filename,
)


def create_zip(files: List[Tuple[Path, str]], compression_level: int = 6) -> Tuple[Path, str, dict]:
    if not files:
        raise HTTPException(status_code=400, detail="Please upload at least one file to zip.")

    level = max(0, min(9, int(compression_level)))
    out_path = make_temp_path(suffix=".zip")
    used_names: Dict[str, int] = {}
    total_uncompressed = 0

    with zipfile.ZipFile(
        out_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=level
    ) as zf:
        for file_path, original_name in files:
            safe_name = sanitize_filename(original_name, "file")
            if safe_name in used_names:
                used_names[safe_name] += 1
                stem = Path(safe_name).stem
                ext = Path(safe_name).suffix
                arc_name = f"{stem}_{used_names[safe_name]}{ext}"
            else:
                used_names[safe_name] = 0
                arc_name = safe_name
            total_uncompressed += file_path.stat().st_size
            zf.write(file_path, arcname=arc_name)

    zip_size = out_path.stat().st_size
    ratio = round((1 - zip_size / total_uncompressed) * 100, 1) if total_uncompressed > 0 else 0.0
    return out_path, "application/zip", {
        "file_count": len(files),
        "uncompressed_size": total_uncompressed,
        "zip_size": zip_size,
        "compression_percent": ratio,
    }


def inspect_zip(zip_path: Path) -> dict:
    zf = safe_extract_zip_check(zip_path)
    entries = []
    total_uncompressed = 0
    total_compressed = 0
    try:
        for info in zf.infolist():
            is_dir = info.is_dir()
            if not is_dir:
                total_uncompressed += info.file_size
                total_compressed += info.compress_size
            entries.append(
                {
                    "name": info.filename,
                    "is_dir": is_dir,
                    "size": info.file_size,
                    "compressed_size": info.compress_size,
                    "modified": (
                        f"{info.date_time[0]:04d}-{info.date_time[1]:02d}-{info.date_time[2]:02d} "
                        f"{info.date_time[3]:02d}:{info.date_time[4]:02d}"
                    ),
                }
            )
    finally:
        zf.close()

    return {
        "entry_count": len([e for e in entries if not e["is_dir"]]),
        "total_uncompressed": total_uncompressed,
        "total_compressed": total_compressed,
        "entries": entries,
    }


def extract_zip_entry(zip_path: Path, entry_name: str) -> Tuple[Path, str, str]:
    zf = safe_extract_zip_check(zip_path)
    try:
        target = None
        for info in zf.infolist():
            if info.filename == entry_name and not info.is_dir():
                target = info
                break
        if target is None:
            raise HTTPException(status_code=404, detail=f"Entry '{entry_name}' not found in archive.")

        data = zf.read(target)
        safe_name = sanitize_filename(Path(target.filename).name, "extracted_file")
        ext = Path(safe_name).suffix.lower()
        out_path = make_temp_path(suffix=ext)
        out_path.write_bytes(data)
        mime, _ = detect_mime_by_magic(data[:4096], safe_name)
        return out_path, safe_name, mime
    finally:
        zf.close()


def _format_bytes(size: int, base: int = 1024) -> str:
    units = ["B", "KiB", "MiB", "GiB", "TiB"] if base == 1024 else ["B", "KB", "MB", "GB", "TB"]
    val = float(size)
    for unit in units:
        if val < base or unit == units[-1]:
            return f"{int(val)} {unit}" if unit == "B" else f"{val:.2f} {unit}"
        val /= base
    return f"{size} B"


def check_file_size(file_path: Path, original_name: str) -> dict:
    size_bytes = file_path.stat().st_size
    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    head = b""
    with file_path.open("rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            if len(head) < 4096:
                head += chunk[: 4096 - len(head)]
            sha256.update(chunk)
            md5.update(chunk)

    mime, label = detect_mime_by_magic(head, original_name)
    ext = Path(original_name).suffix.lower() or "(none)"

    extra = {}
    if mime.startswith("image/"):
        try:
            from PIL import Image
            with Image.open(file_path) as img:
                extra["image_dimensions"] = f"{img.width} × {img.height} px"
                extra["image_mode"] = img.mode
                extra["image_format"] = img.format
        except Exception:
            pass
    elif mime == "application/pdf":
        try:
            import fitz
            with fitz.open(str(file_path)) as doc:
                extra["pdf_pages"] = len(doc)
        except Exception:
            pass

    return {
        "filename": original_name,
        "extension": ext,
        "mime_type": mime,
        "format_label": label,
        "bytes": size_bytes,
        "bits": size_bytes * 8,
        "kb_decimal": round(size_bytes / 1000, 3),
        "mb_decimal": round(size_bytes / 1_000_000, 4),
        "gb_decimal": round(size_bytes / 1_000_000_000, 6),
        "kib_binary": round(size_bytes / 1024, 3),
        "mib_binary": round(size_bytes / (1024 ** 2), 4),
        "gib_binary": round(size_bytes / (1024 ** 3), 6),
        "human_binary": _format_bytes(size_bytes, 1024),
        "human_decimal": _format_bytes(size_bytes, 1000),
        "sha256": sha256.hexdigest(),
        "md5": md5.hexdigest(),
        "extra": extra,
    }


def generate_qr_code(
    data: str,
    fill_color: str = "#1e2a5e",
    back_color: str = "#ffffff",
    box_size: int = 10,
    border: int = 4,
    error_correction: str = "M",
    output_format: str = "png",
) -> Tuple[Path, str, str]:
    if not data or not data.strip():
        raise HTTPException(status_code=400, detail="QR code content cannot be empty.")

    try:
        import qrcode
        import qrcode.image.svg
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="qrcode is not installed. Install it with: pip install qrcode[pil]",
        ) from exc

    ec_map = {
        "L": qrcode.constants.ERROR_CORRECT_L,
        "M": qrcode.constants.ERROR_CORRECT_M,
        "Q": qrcode.constants.ERROR_CORRECT_Q,
        "H": qrcode.constants.ERROR_CORRECT_H,
    }
    ec = ec_map.get(error_correction.upper(), qrcode.constants.ERROR_CORRECT_M)
    box_size = max(4, min(30, int(box_size)))
    border = max(1, min(10, int(border)))

    qr = qrcode.QRCode(
        version=None,
        error_correction=ec,
        box_size=box_size,
        border=border,
    )
    qr.add_data(data)
    qr.make(fit=True)

    fmt = output_format.lower().strip()
    if fmt == "svg":
        factory = qrcode.image.svg.SvgPathImage
        img = qr.make_image(image_factory=factory)
        out_path = make_temp_path(suffix=".svg")
        img.save(str(out_path))
        return out_path, "image/svg+xml", ".svg"

    try:
        img = qr.make_image(fill_color=fill_color, back_color=back_color)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid color value: {exc}") from exc

    out_path = make_temp_path(suffix=".png")
    img.save(str(out_path))
    return out_path, "image/png", ".png"


def generate_barcode(
    data: str,
    barcode_type: str = "code128",
    output_format: str = "png",
    show_text: bool = True,
) -> Tuple[Path, str, str]:
    if not data or not data.strip():
        raise HTTPException(status_code=400, detail="Barcode data cannot be empty.")

    try:
        import barcode
        from barcode.writer import ImageWriter, SVGWriter
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="python-barcode is not installed. Install it with: pip install python-barcode",
        ) from exc

    btype = barcode_type.lower().strip()
    supported = {"code128", "code39", "ean13", "ean8", "upca", "isbn13", "isbn10", "issn", "pzn"}
    if btype not in supported:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported barcode type '{barcode_type}'. Supported: {', '.join(sorted(supported))}",
        )

    fmt = output_format.lower().strip()
    is_svg = fmt == "svg"
    writer = SVGWriter() if is_svg else ImageWriter()
    ext = ".svg" if is_svg else ".png"
    mime = "image/svg+xml" if is_svg else "image/png"

    try:
        cls = barcode.get_barcode_class(btype)
        code = cls(data.strip(), writer=writer)
        out_base = make_temp_path(suffix="")
        options = {
            "write_text": show_text,
            "quiet_zone": 4.0,
            "module_height": 15.0,
            "font_size": 10,
            "text_distance": 5.0,
        }
        saved_path = Path(code.save(str(out_base), options=options))
        if saved_path.suffix.lower() != ext:
            target = saved_path.with_suffix(ext)
            saved_path.rename(target)
            saved_path = target
        return saved_path, mime, ext
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid data for {barcode_type.upper()} barcode: {exc}",
        ) from exc


def format_json(
    raw_json: str,
    indent: int = 2,
    sort_keys: bool = False,
    minify: bool = False,
) -> dict:
    if raw_json is None or not raw_json.strip():
        raise HTTPException(status_code=400, detail="Please enter JSON text.")

    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}",
        ) from exc

    if minify:
        formatted = json.dumps(parsed, separators=(",", ":"), sort_keys=sort_keys, ensure_ascii=False)
    else:
        safe_indent = max(0, min(8, int(indent)))
        formatted = json.dumps(parsed, indent=safe_indent, sort_keys=sort_keys, ensure_ascii=False)

    def count_nodes(obj):
        if isinstance(obj, dict):
            return 1 + sum(count_nodes(v) for v in obj.values())
        if isinstance(obj, list):
            return 1 + sum(count_nodes(v) for v in obj)
        return 1

    return {
        "valid": True,
        "formatted": formatted,
        "root_type": type(parsed).__name__,
        "node_count": count_nodes(parsed),
        "char_count": len(formatted),
        "byte_size": len(formatted.encode("utf-8")),
    }


def base64_encode_text(text: str, url_safe: bool = False) -> dict:
    raw = text.encode("utf-8")
    encoded = (
        base64.urlsafe_b64encode(raw).decode("ascii")
        if url_safe
        else base64.b64encode(raw).decode("ascii")
    )
    return {
        "encoded": encoded,
        "input_bytes": len(raw),
        "output_length": len(encoded),
    }


def base64_encode_file(file_path: Path, filename: str, include_data_uri: bool = True) -> dict:
    data = file_path.read_bytes()
    mime, _ = detect_mime_by_magic(data[:4096], filename)
    b64 = base64.b64encode(data).decode("ascii")
    result = f"data:{mime};base64,{b64}" if include_data_uri else b64
    return {
        "encoded": result,
        "mime_type": mime,
        "filename": filename,
        "input_bytes": len(data),
        "output_length": len(result),
    }


def base64_decode_to_text(b64_string: str, url_safe: bool = False) -> dict:
    cleaned = b64_string.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Please enter Base64 data.")
    if cleaned.startswith("data:") and "," in cleaned:
        cleaned = cleaned.split(",", 1)[1]
    cleaned = "".join(cleaned.split())
    # Add missing padding
    pad = len(cleaned) % 4
    if pad:
        cleaned += "=" * (4 - pad)
    try:
        raw = (
            base64.urlsafe_b64decode(cleaned)
            if url_safe
            else base64.b64decode(cleaned, validate=True)
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid Base64 string: {exc}") from exc

    mime, label = detect_mime_by_magic(raw[:4096], "")
    try:
        text = raw.decode("utf-8")
        is_text = True
    except UnicodeDecodeError:
        text = ""
        is_text = False

    return {
        "decoded_text": text,
        "is_text": is_text,
        "byte_size": len(raw),
        "detected_mime": mime,
        "detected_label": label,
    }


def base64_decode_to_file(b64_string: str, filename: str = "decoded_file") -> Tuple[Path, str, str]:
    cleaned = b64_string.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Please enter Base64 data.")
    detected_ext = ""
    if cleaned.startswith("data:") and "," in cleaned:
        header, cleaned = cleaned.split(",", 1)
        mime_part = header[5:].split(";")[0].strip()
        ext_map = {
            "image/png": ".png",
            "image/jpeg": ".jpg",
            "image/webp": ".webp",
            "image/gif": ".gif",
            "application/pdf": ".pdf",
            "text/plain": ".txt",
            "application/json": ".json",
            "application/zip": ".zip",
        }
        detected_ext = ext_map.get(mime_part, "")
    cleaned = "".join(cleaned.split())
    pad = len(cleaned) % 4
    if pad:
        cleaned += "=" * (4 - pad)
    try:
        raw = base64.b64decode(cleaned, validate=False)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid Base64 data: {exc}") from exc

    mime, _ = detect_mime_by_magic(raw[:4096], filename)
    safe_name = sanitize_filename(filename, "decoded_file")
    if not Path(safe_name).suffix and detected_ext:
        safe_name = f"{safe_name}{detected_ext}"
    out_path = make_temp_path(suffix=Path(safe_name).suffix or ".bin")
    out_path.write_bytes(raw)
    return out_path, mime, safe_name
