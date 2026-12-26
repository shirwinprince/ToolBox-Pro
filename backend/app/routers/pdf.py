from typing import List

from fastapi import APIRouter, File, Form, UploadFile

from app.services import pdf_service
from app.utils.file_utils import (
    ALLOWED_IMAGE_EXTENSIONS,
    ALLOWED_PDF_EXTENSIONS,
    cleanup_paths,
    get_stem,
    make_download_response,
    save_upload_file,
)

router = APIRouter(prefix="/pdf", tags=["PDF Tools"])


@router.post("/merge", summary="Merge multiple PDF files into one")
async def merge_endpoint(files: List[UploadFile] = File(...)):
    saved_paths = []
    try:
        for upload in files:
            p, _, _ = await save_upload_file(upload, ALLOWED_PDF_EXTENSIONS)
            saved_paths.append(p)
        out_path, mime, meta = pdf_service.merge_pdfs(saved_paths)
    except Exception:
        cleanup_paths(saved_paths)
        raise

    return make_download_response(
        out_path,
        "merged_document.pdf",
        mime,
        cleanup=saved_paths,
        extra_headers={
            "X-Page-Count": meta["total_pages"],
            "X-Merged-Files": meta["merged_files"],
        },
    )


@router.post("/split", summary="Split a PDF by all pages, every N pages, or ranges")
async def split_endpoint(
    file: UploadFile = File(...),
    mode: str = Form("all"),
    ranges: str = Form(""),
    every_n: int = Form(1),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.split_pdf(
            in_path, mode=mode, ranges=ranges, every_n=every_n, base_name=stem
        )
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}_split{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Parts-Count": meta["parts"],
            "X-Total-Pages": meta["total_pages"],
        },
    )


@router.post("/compress", summary="Compress a PDF file")
async def compress_endpoint(
    file: UploadFile = File(...),
    level: str = Form("medium"),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.compress_pdf(in_path, level=level)
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}_compressed.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Original-Size": meta["original_size"],
            "X-Output-Size": meta["compressed_size"],
            "X-Saved-Percent": meta["saved_percent"],
            "X-Page-Count": meta["pages"],
            "X-Images-Recompressed": meta["images_recompressed"],
        },
    )


@router.post("/rotate", summary="Rotate all or selected PDF pages")
async def rotate_endpoint(
    file: UploadFile = File(...),
    angle: int = Form(90),
    pages: str = Form(""),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.rotate_pdf(in_path, angle=angle, pages_spec=pages)
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}_rotated.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Rotated-Pages": meta["rotated_pages"],
            "X-Total-Pages": meta["total_pages"],
        },
    )


@router.post("/to-images", summary="Convert PDF pages to PNG or JPG images")
async def pdf_to_images_endpoint(
    file: UploadFile = File(...),
    image_format: str = Form("png"),
    dpi: int = Form(150),
    pages: str = Form(""),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.pdf_to_images(
            in_path, image_format=image_format, dpi=dpi, pages_spec=pages, base_name=stem
        )
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}_images{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Page-Count": meta["page_count"],
            "X-DPI": meta["dpi"],
        },
    )


@router.post("/images-to-pdf", summary="Convert uploaded images into a PDF document")
async def images_to_pdf_endpoint(
    files: List[UploadFile] = File(...),
    page_size: str = Form("a4"),
    orientation: str = Form("portrait"),
    margin_mm: float = Form(10.0),
):
    saved_paths = []
    first_stem = "images"
    try:
        for idx, upload in enumerate(files):
            p, orig_name, _ = await save_upload_file(upload, ALLOWED_IMAGE_EXTENSIONS)
            saved_paths.append(p)
            if idx == 0:
                first_stem = get_stem(orig_name, "images")
        out_path, mime, meta = pdf_service.images_to_pdf(
            saved_paths, page_size=page_size, orientation=orientation, margin_mm=margin_mm
        )
    except Exception:
        cleanup_paths(saved_paths)
        raise

    return make_download_response(
        out_path,
        f"{first_stem}.pdf",
        mime,
        cleanup=saved_paths,
        extra_headers={"X-Page-Count": meta["page_count"]},
    )


@router.post("/extract-pages", summary="Extract specific pages from a PDF")
async def extract_pages_endpoint(
    file: UploadFile = File(...),
    pages: str = Form(...),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.extract_pdf_pages(in_path, pages_spec=pages)
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}_extracted.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Extracted-Pages": meta["extracted_pages"],
            "X-Total-Pages": meta["total_pages"],
        },
    )


@router.post("/to-word", summary="Convert PDF to editable Word (.docx)")
async def pdf_to_word_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.pdf_to_word(in_path)
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}.docx",
        mime,
        cleanup=[in_path],
        extra_headers={"X-Conversion-Engine": meta["engine"]},
    )


@router.post("/to-excel", summary="Extract tables/text from PDF to Excel (.xlsx)")
async def pdf_to_excel_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = pdf_service.pdf_to_excel(in_path)
    except Exception:
        cleanup_paths([in_path])
        raise

    return make_download_response(
        out_path,
        f"{stem}.xlsx",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Tables-Found": meta["tables_found"],
            "X-Page-Count": meta["pages"],
        },
    )
