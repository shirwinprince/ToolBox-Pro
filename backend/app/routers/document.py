from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.services import document_service
from app.utils.file_utils import (
    ALLOWED_EXCEL_EXTENSIONS,
    ALLOWED_PDF_EXTENSIONS,
    ALLOWED_PPT_EXTENSIONS,
    ALLOWED_TXT_EXTENSIONS,
    ALLOWED_WORD_EXTENSIONS,
    cleanup_paths,
    get_stem,
    make_download_response,
    save_upload_file,
)

router = APIRouter(prefix="/documents", tags=["Document Converters"])


@router.post("/word-to-pdf", summary="Convert Word (.docx/.doc) to PDF")
async def word_to_pdf_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_WORD_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = document_service.word_to_pdf(in_path)
    except Exception:
        cleanup_paths([in_path])
        raise
    return make_download_response(
        out_path,
        f"{stem}.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={"X-Conversion-Engine": meta["engine"]},
    )


@router.post("/excel-to-pdf", summary="Convert Excel (.xlsx/.xls/.csv) to PDF")
async def excel_to_pdf_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_EXCEL_EXTENSIONS)
    stem = get_stem(orig_name, "spreadsheet")
    try:
        out_path, mime, meta = document_service.excel_to_pdf(in_path)
    except Exception:
        cleanup_paths([in_path])
        raise
    return make_download_response(
        out_path,
        f"{stem}.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={"X-Conversion-Engine": meta["engine"]},
    )


@router.post("/ppt-to-pdf", summary="Convert PowerPoint (.pptx/.ppt) to PDF")
async def ppt_to_pdf_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PPT_EXTENSIONS)
    stem = get_stem(orig_name, "presentation")
    try:
        out_path, mime, meta = document_service.ppt_to_pdf(in_path)
    except Exception:
        cleanup_paths([in_path])
        raise
    return make_download_response(
        out_path,
        f"{stem}.pdf",
        mime,
        cleanup=[in_path],
        extra_headers={"X-Conversion-Engine": meta["engine"]},
    )


@router.post("/txt-to-pdf", summary="Convert plain text or TXT file to PDF")
async def txt_to_pdf_endpoint(
    file: Optional[UploadFile] = File(None),
    text: Optional[str] = Form(None),
    title: str = Form(""),
    font_size: int = Form(11),
    page_size: str = Form("a4"),
):
    stem = "document"
    content = text or ""
    in_path = None
    if file is not None and file.filename:
        in_path, orig_name, _ = await save_upload_file(file, ALLOWED_TXT_EXTENSIONS)
        try:
            content = in_path.read_text(encoding="utf-8", errors="replace")
            stem = get_stem(orig_name, "document")
        finally:
            cleanup_paths([in_path])

    if not content.strip():
        raise HTTPException(status_code=400, detail="Please upload a text file or enter text content.")

    out_path, mime, meta = document_service.txt_to_pdf(
        content, title=title, font_size=font_size, page_size=page_size
    )
    return make_download_response(
        out_path,
        f"{stem}.pdf",
        mime,
        extra_headers={"X-Conversion-Engine": meta["engine"]},
    )


@router.post("/pdf-to-word", summary="Convert PDF to Word (.docx)")
async def doc_pdf_to_word_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = document_service.doc_pdf_to_word(in_path)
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


@router.post("/pdf-to-excel", summary="Convert PDF to Excel (.xlsx)")
async def doc_pdf_to_excel_endpoint(file: UploadFile = File(...)):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = document_service.doc_pdf_to_excel(in_path)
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


@router.post("/pdf-to-jpg", summary="Convert PDF pages to JPG images")
async def doc_pdf_to_jpg_endpoint(
    file: UploadFile = File(...),
    dpi: int = Form(150),
    pages: str = Form(""),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_PDF_EXTENSIONS)
    stem = get_stem(orig_name, "document")
    try:
        out_path, mime, meta = document_service.doc_pdf_to_jpg(
            in_path, dpi=dpi, pages_spec=pages, base_name=stem
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    return make_download_response(
        out_path,
        f"{stem}_jpg{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={"X-Page-Count": meta["page_count"]},
    )
