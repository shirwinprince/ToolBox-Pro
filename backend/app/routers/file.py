from typing import List, Optional

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from app.services import file_service
from app.utils.file_utils import (
    ALLOWED_ZIP_EXTENSIONS,
    cleanup_paths,
    make_download_response,
    sanitize_filename,
    save_upload_file,
)

router = APIRouter(prefix="/files", tags=["File Tools"])


class JsonFormatRequest(BaseModel):
    raw_json: str
    indent: int = 2
    sort_keys: bool = False
    minify: bool = False


class Base64TextRequest(BaseModel):
    text: str
    url_safe: bool = False


class Base64DecodeFileRequest(BaseModel):
    data: str
    filename: str = "decoded_file"


class QrCodeRequest(BaseModel):
    data: str
    fill_color: str = "#1e2a5e"
    back_color: str = "#ffffff"
    box_size: int = 10
    border: int = 4
    error_correction: str = "M"
    output_format: str = "png"


class BarcodeRequest(BaseModel):
    data: str
    barcode_type: str = "code128"
    output_format: str = "png"
    show_text: bool = True


@router.post("/zip-create", summary="Create a ZIP archive from multiple uploaded files")
async def zip_create_endpoint(
    files: List[UploadFile] = File(...),
    archive_name: str = Form("archive.zip"),
    compression_level: int = Form(6),
):
    saved = []
    paths_only = []
    try:
        for upload in files:
            p, orig_name, _ = await save_upload_file(upload)
            saved.append((p, orig_name))
            paths_only.append(p)
        out_path, mime, meta = file_service.create_zip(saved, compression_level=compression_level)
    except Exception:
        cleanup_paths(paths_only)
        raise

    clean_name = sanitize_filename(archive_name, "archive.zip")
    if not clean_name.lower().endswith(".zip"):
        clean_name = f"{clean_name}.zip"

    return make_download_response(
        out_path,
        clean_name,
        mime,
        cleanup=paths_only,
        extra_headers={
            "X-File-Count": meta["file_count"],
            "X-Original-Size": meta["uncompressed_size"],
            "X-Output-Size": meta["zip_size"],
            "X-Saved-Percent": meta["compression_percent"],
        },
    )


@router.post("/zip-inspect", summary="Inspect entries inside a ZIP archive safely")
async def zip_inspect_endpoint(file: UploadFile = File(...)):
    in_path, _, _ = await save_upload_file(file, ALLOWED_ZIP_EXTENSIONS)
    try:
        return file_service.inspect_zip(in_path)
    finally:
        cleanup_paths([in_path])


@router.post("/zip-extract-entry", summary="Extract a single file from a ZIP archive")
async def zip_extract_entry_endpoint(
    file: UploadFile = File(...),
    entry_name: str = Form(...),
):
    in_path, _, _ = await save_upload_file(file, ALLOWED_ZIP_EXTENSIONS)
    try:
        out_path, safe_name, mime = file_service.extract_zip_entry(in_path, entry_name)
    except Exception:
        cleanup_paths([in_path])
        raise
    return make_download_response(out_path, safe_name, mime, cleanup=[in_path])


@router.post("/size-check", summary="Analyze file size, MIME type, metadata, and checksums")
async def size_check_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file)
    try:
        return file_service.check_file_size(in_path, orig_name)
    finally:
        cleanup_paths([in_path])


@router.post("/qr-code", summary="Generate a QR code image (PNG or SVG)")
async def qr_code_endpoint(payload: QrCodeRequest):
    out_path, mime, ext = file_service.generate_qr_code(
        data=payload.data,
        fill_color=payload.fill_color,
        back_color=payload.back_color,
        box_size=payload.box_size,
        border=payload.border,
        error_correction=payload.error_correction,
        output_format=payload.output_format,
    )
    return make_download_response(out_path, f"qrcode{ext}", mime)


@router.post("/barcode", summary="Generate a barcode image (PNG or SVG)")
async def barcode_endpoint(payload: BarcodeRequest):
    out_path, mime, ext = file_service.generate_barcode(
        data=payload.data,
        barcode_type=payload.barcode_type,
        output_format=payload.output_format,
        show_text=payload.show_text,
    )
    return make_download_response(out_path, f"barcode_{payload.barcode_type}{ext}", mime)


@router.post("/json-format", summary="Validate, format, or minify JSON")
async def json_format_endpoint(payload: JsonFormatRequest):
    return file_service.format_json(
        raw_json=payload.raw_json,
        indent=payload.indent,
        sort_keys=payload.sort_keys,
        minify=payload.minify,
    )


@router.post("/base64-encode-text", summary="Encode text to Base64")
async def base64_encode_text_endpoint(payload: Base64TextRequest):
    return file_service.base64_encode_text(payload.text, url_safe=payload.url_safe)


@router.post("/base64-encode-file", summary="Encode an uploaded file to Base64")
async def base64_encode_file_endpoint(
    file: UploadFile = File(...),
    include_data_uri: bool = Form(True),
):
    in_path, orig_name, _ = await save_upload_file(file, max_bytes=15 * 1024 * 1024)
    try:
        return file_service.base64_encode_file(
            in_path, orig_name, include_data_uri=include_data_uri
        )
    finally:
        cleanup_paths([in_path])


@router.post("/base64-decode-text", summary="Decode Base64 string to text")
async def base64_decode_text_endpoint(payload: Base64TextRequest):
    return file_service.base64_decode_to_text(payload.text, url_safe=payload.url_safe)


@router.post("/base64-decode-file", summary="Decode Base64 string to downloadable file")
async def base64_decode_file_endpoint(payload: Base64DecodeFileRequest):
    out_path, mime, filename = file_service.base64_decode_to_file(
        payload.data, filename=payload.filename
    )
    return make_download_response(out_path, filename, mime)
