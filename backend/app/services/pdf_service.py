from pathlib import Path
from typing import List, Set, Tuple
import re
import zipfile

from fastapi import HTTPException
from PIL import Image

from app.config import get_settings
from app.services.image_service import images_to_pdf as _images_to_pdf
from app.utils.file_utils import make_temp_dir, make_temp_path, cleanup_paths


def _parse_page_spec(spec: str, total_pages: int) -> List[int]:
    """Parse 1-indexed page specification like '1,3-5,8' into sorted unique 0-indexed page indices."""
    cleaned = spec.strip()
    if not cleaned:
        raise HTTPException(status_code=400, detail="Page selection cannot be empty.")

    pages: List[int] = []
    seen: Set[int] = set()
    parts = [p.strip() for p in cleaned.split(",") if p.strip()]
    for part in parts:
        m = re.fullmatch(r"(\d+)\s*-\s*(\d+)", part)
        if m:
            start, end = int(m.group(1)), int(m.group(2))
            if start < 1 or end < 1 or start > total_pages or end > total_pages:
                raise HTTPException(
                    status_code=400,
                    detail=f"Page range '{part}' is out of bounds (document has {total_pages} pages).",
                )
            step = 1 if start <= end else -1
            for p in range(start, end + step, step):
                idx = p - 1
                if idx not in seen:
                    pages.append(idx)
                    seen.add(idx)
        elif re.fullmatch(r"\d+", part):
            p = int(part)
            if p < 1 or p > total_pages:
                raise HTTPException(
                    status_code=400,
                    detail=f"Page number {p} is out of bounds (document has {total_pages} pages).",
                )
            idx = p - 1
            if idx not in seen:
                pages.append(idx)
                seen.add(idx)
        else:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid page specification '{part}'. Use formats like '1,3-5,8'.",
            )

    if not pages:
        raise HTTPException(status_code=400, detail="No valid pages selected.")
    return pages


def _check_page_limit(count: int) -> None:
    limit = get_settings().max_pdf_pages
    if count > limit:
        raise HTTPException(
            status_code=400,
            detail=f"PDF has {count} pages, exceeding the limit of {limit} pages.",
        )


def merge_pdfs(pdf_paths: List[Path]) -> Tuple[Path, str, dict]:
    from pypdf import PdfReader, PdfWriter

    if len(pdf_paths) < 2:
        raise HTTPException(status_code=400, detail="Please upload at least two PDF files to merge.")

    writer = PdfWriter()
    total_pages = 0
    for path in pdf_paths:
        try:
            reader = PdfReader(str(path))
            if reader.is_encrypted:
                raise HTTPException(
                    status_code=400, detail="One or more PDFs are password-protected."
                )
            for page in reader.pages:
                writer.add_page(page)
                total_pages += 1
                _check_page_limit(total_pages)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid PDF file: {exc}") from exc

    out_path = make_temp_path(suffix=".pdf")
    with out_path.open("wb") as f:
        writer.write(f)

    return out_path, "application/pdf", {
        "merged_files": len(pdf_paths),
        "total_pages": total_pages,
    }


def split_pdf(
    pdf_path: Path,
    mode: str = "all",
    ranges: str = "",
    every_n: int = 1,
    base_name: str = "split",
) -> Tuple[Path, str, dict]:
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    if reader.is_encrypted:
        raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")

    total = len(reader.pages)
    _check_page_limit(total)

    groups: List[Tuple[str, List[int]]] = []
    if mode == "ranges":
        if not ranges.strip():
            raise HTTPException(status_code=400, detail="Please specify page ranges (e.g. 1-2, 3-5).")
        for i, segment in enumerate([s.strip() for s in ranges.split(",") if s.strip()], start=1):
            indices = _parse_page_spec(segment, total)
            label = segment.replace(" ", "")
            groups.append((f"{base_name}_part{i}_p{label}.pdf", indices))
    elif mode == "every":
        n = max(1, min(total, int(every_n)))
        for start in range(0, total, n):
            end = min(total, start + n)
            indices = list(range(start, end))
            groups.append((f"{base_name}_p{start + 1}-{end}.pdf", indices))
    else:  # "all" -> each page separate
        for idx in range(total):
            groups.append((f"{base_name}_page_{idx + 1}.pdf", [idx]))

    # Single group -> return single PDF directly
    if len(groups) == 1:
        _, indices = groups[0]
        writer = PdfWriter()
        for idx in indices:
            writer.add_page(reader.pages[idx])
        out_path = make_temp_path(suffix=".pdf")
        with out_path.open("wb") as f:
            writer.write(f)
        return out_path, "application/pdf", {
            "parts": 1,
            "total_pages": total,
            "extension": ".pdf",
        }

    work_dir = make_temp_dir()
    out_zip = make_temp_path(suffix=".zip")
    try:
        with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for fname, indices in groups:
                writer = PdfWriter()
                for idx in indices:
                    writer.add_page(reader.pages[idx])
                part_path = work_dir / fname
                with part_path.open("wb") as pf:
                    writer.write(pf)
                zf.write(part_path, arcname=fname)
    finally:
        cleanup_paths([work_dir])

    return out_zip, "application/zip", {
        "parts": len(groups),
        "total_pages": total,
        "extension": ".zip",
    }


def extract_pdf_pages(pdf_path: Path, pages_spec: str) -> Tuple[Path, str, dict]:
    from pypdf import PdfReader, PdfWriter

    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    if reader.is_encrypted:
        raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")

    total = len(reader.pages)
    indices = _parse_page_spec(pages_spec, total)

    writer = PdfWriter()
    for idx in indices:
        writer.add_page(reader.pages[idx])

    out_path = make_temp_path(suffix=".pdf")
    with out_path.open("wb") as f:
        writer.write(f)

    return out_path, "application/pdf", {
        "extracted_pages": len(indices),
        "total_pages": total,
    }


def rotate_pdf(pdf_path: Path, angle: int = 90, pages_spec: str = "") -> Tuple[Path, str, dict]:
    from pypdf import PdfReader, PdfWriter

    if angle not in (90, 180, 270, -90, -180, -270):
        raise HTTPException(status_code=400, detail="Angle must be 90, 180, or 270 degrees.")

    try:
        reader = PdfReader(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    if reader.is_encrypted:
        raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")

    total = len(reader.pages)
    target_set = (
        set(_parse_page_spec(pages_spec, total))
        if pages_spec.strip()
        else set(range(total))
    )

    writer = PdfWriter()
    for idx, page in enumerate(reader.pages):
        if idx in target_set:
            page.rotate(angle)
        writer.add_page(page)

    out_path = make_temp_path(suffix=".pdf")
    with out_path.open("wb") as f:
        writer.write(f)

    return out_path, "application/pdf", {
        "rotated_pages": len(target_set),
        "total_pages": total,
        "angle": angle,
    }


def compress_pdf(pdf_path: Path, level: str = "medium") -> Tuple[Path, str, dict]:
    import fitz

    original_size = pdf_path.stat().st_size
    level = level.lower().strip()
    if level not in ("low", "medium", "high"):
        level = "medium"

    # Low: lossless deflate + garbage collection
    # Medium: moderate image recompression (JPEG q=68, max dim 1600)
    # High: aggressive image recompression (JPEG q=45, max dim 1200)
    img_quality = {"low": None, "medium": 68, "high": 45}[level]
    img_max_dim = {"low": None, "medium": 1600, "high": 1200}[level]

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")
        _check_page_limit(len(doc))

        images_recompressed = 0
        if img_quality is not None:
            seen_xrefs: Set[int] = set()
            for page in doc:
                for img_info in page.get_images(full=True):
                    xref = img_info[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        pix = fitz.Pixmap(doc, xref)
                        if pix.n - pix.alpha > 3:
                            pix = fitz.Pixmap(fitz.csRGB, pix)
                        mode = "RGBA" if pix.alpha else ("L" if pix.n == 1 else "RGB")
                        pil_img = Image.frombytes(mode, (pix.width, pix.height), pix.samples)
                        if pil_img.mode == "RGBA":
                            bg = Image.new("RGB", pil_img.size, (255, 255, 255))
                            bg.paste(pil_img, mask=pil_img.split()[3])
                            pil_img = bg
                        elif pil_img.mode == "L":
                            pil_img = pil_img.convert("RGB")
                        if max(pil_img.size) > img_max_dim:
                            pil_img.thumbnail((img_max_dim, img_max_dim), Image.Resampling.LANCZOS)
                        import io
                        buf = io.BytesIO()
                        pil_img.save(buf, format="JPEG", quality=img_quality, optimize=True)
                        new_stream = buf.getvalue()
                        orig_stream = doc.extract_image(xref).get("image", b"")
                        if len(new_stream) < len(orig_stream):
                            page.replace_image(xref, stream=new_stream)
                            images_recompressed += 1
                    except Exception:
                        continue

        out_path = make_temp_path(suffix=".pdf")
        doc.save(
            str(out_path),
            garbage=4,
            deflate=True,
            deflate_images=True,
            deflate_fonts=True,
            clean=True,
        )
        page_count = len(doc)
    finally:
        doc.close()

    new_size = out_path.stat().st_size
    saved_pct = round((1 - new_size / original_size) * 100, 1) if original_size > 0 else 0.0
    return out_path, "application/pdf", {
        "original_size": original_size,
        "compressed_size": new_size,
        "saved_percent": saved_pct,
        "pages": page_count,
        "images_recompressed": images_recompressed,
        "level": level,
    }


def pdf_to_images(
    pdf_path: Path,
    image_format: str = "png",
    dpi: int = 150,
    pages_spec: str = "",
    base_name: str = "page",
) -> Tuple[Path, str, dict]:
    import fitz

    fmt = image_format.lower().strip().lstrip(".")
    if fmt in ("jpg", "jpeg"):
        fmt = "jpeg"
        ext = ".jpg"
        mime = "image/jpeg"
    else:
        fmt = "png"
        ext = ".png"
        mime = "image/png"

    dpi = max(72, min(300, int(dpi)))
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")
        total = len(doc)
        _check_page_limit(total)
        indices = _parse_page_spec(pages_spec, total) if pages_spec.strip() else list(range(total))

        if len(indices) == 1:
            page = doc[indices[0]]
            pix = page.get_pixmap(matrix=matrix, alpha=False)
            out_path = make_temp_path(suffix=ext)
            if fmt == "jpeg":
                img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                img.save(out_path, format="JPEG", quality=92, optimize=True)
            else:
                pix.save(str(out_path))
            return out_path, mime, {"page_count": 1, "extension": ext, "dpi": dpi}

        out_zip = make_temp_path(suffix=".zip")
        work_dir = make_temp_dir()
        try:
            with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for idx in indices:
                    page = doc[idx]
                    pix = page.get_pixmap(matrix=matrix, alpha=False)
                    fname = f"{base_name}_page_{idx + 1}{ext}"
                    img_path = work_dir / fname
                    if fmt == "jpeg":
                        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
                        img.save(img_path, format="JPEG", quality=92, optimize=True)
                    else:
                        pix.save(str(img_path))
                    zf.write(img_path, arcname=fname)
        finally:
            cleanup_paths([work_dir])

        return out_zip, "application/zip", {
            "page_count": len(indices),
            "extension": ".zip",
            "dpi": dpi,
        }
    finally:
        doc.close()


def images_to_pdf(
    image_paths: List[Path],
    page_size: str = "a4",
    orientation: str = "portrait",
    margin_mm: float = 10.0,
) -> Tuple[Path, str, dict]:
    return _images_to_pdf(image_paths, page_size=page_size, orientation=orientation, margin_mm=margin_mm)


def pdf_to_word(pdf_path: Path) -> Tuple[Path, str, dict]:
    try:
        from pdf2docx import Converter
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="pdf2docx is not installed on the server. Install it with: pip install pdf2docx",
        ) from exc

    out_path = make_temp_path(suffix=".docx")
    cv = None
    try:
        cv = Converter(str(pdf_path))
        cv.convert(str(out_path))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"PDF to Word conversion failed: {exc}") from exc
    finally:
        if cv is not None:
            try:
                cv.close()
            except Exception:
                pass

    if not out_path.exists() or out_path.stat().st_size == 0:
        raise HTTPException(status_code=500, detail="Conversion produced an empty Word document.")

    return (
        out_path,
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        {"engine": "pdf2docx"},
    )


def pdf_to_excel(pdf_path: Path) -> Tuple[Path, str, dict]:
    import fitz
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment

    try:
        doc = fitz.open(str(pdf_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid or corrupted PDF: {exc}") from exc

    wb = Workbook()
    # Remove default sheet later if we add real ones
    default_ws = wb.active
    tables_found = 0
    header_fill = PatternFill(start_color="1E2A5E", end_color="1E2A5E", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True)

    try:
        if doc.is_encrypted:
            raise HTTPException(status_code=400, detail="Password-protected PDFs are not supported.")
        _check_page_limit(len(doc))

        for page_idx, page in enumerate(doc, start=1):
            page_tables = []
            if hasattr(page, "find_tables"):
                try:
                    found = page.find_tables()
                    page_tables = found.tables if found else []
                except Exception:
                    page_tables = []

            if page_tables:
                for t_idx, table in enumerate(page_tables, start=1):
                    rows = table.extract()
                    if not rows:
                        continue
                    sheet_title = f"P{page_idx}_Table{t_idx}"[:31]
                    ws = wb.create_sheet(title=sheet_title)
                    for r_idx, row in enumerate(rows, start=1):
                        cleaned = [str(cell).strip() if cell is not None else "" for cell in row]
                        ws.append(cleaned)
                        if r_idx == 1:
                            for col_idx in range(1, len(cleaned) + 1):
                                c = ws.cell(row=1, column=col_idx)
                                c.fill = header_fill
                                c.font = header_font
                                c.alignment = Alignment(vertical="center")
                    for col in ws.columns:
                        max_len = max((len(str(c.value or "")) for c in col), default=10)
                        ws.column_dimensions[col[0].column_letter].width = min(60, max(10, max_len + 3))
                    tables_found += 1

        if tables_found == 0:
            # Fallback: extract structured text lines per page into sheets
            ws = default_ws
            ws.title = "Extracted_Content"
            ws.append(["Page", "Line", "Content"])
            for col_idx in range(1, 4):
                c = ws.cell(row=1, column=col_idx)
                c.fill = header_fill
                c.font = header_font
            row_count = 0
            for page_idx, page in enumerate(doc, start=1):
                text = page.get_text("text") or ""
                for line_idx, line in enumerate(text.splitlines(), start=1):
                    stripped = line.strip()
                    if stripped:
                        ws.append([page_idx, line_idx, stripped])
                        row_count += 1
            ws.column_dimensions["A"].width = 8
            ws.column_dimensions["B"].width = 8
            ws.column_dimensions["C"].width = 80
            if row_count == 0:
                ws.append([1, 1, "No selectable text or tables found in this PDF."])
        else:
            wb.remove(default_ws)

        out_path = make_temp_path(suffix=".xlsx")
        wb.save(str(out_path))
        page_count = len(doc)
    finally:
        doc.close()

    return (
        out_path,
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        {"tables_found": tables_found, "pages": page_count},
    )
