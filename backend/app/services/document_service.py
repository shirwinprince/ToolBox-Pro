from pathlib import Path
from typing import Tuple
import csv
import io
import subprocess
import xml.sax.saxutils as saxutils

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
)

from app.config import get_settings
from app.services.pdf_service import pdf_to_excel, pdf_to_images, pdf_to_word
from app.utils.file_utils import cleanup_paths, make_temp_dir, make_temp_path


def _convert_with_libreoffice(input_path: Path, target_ext: str = "pdf") -> Path | None:
    settings = get_settings()
    soffice = settings.find_libreoffice()
    if not soffice:
        return None

    out_dir = make_temp_dir(prefix="lo_")
    profile_dir = make_temp_dir(prefix="loprof_")
    try:
        profile_uri = profile_dir.resolve().as_uri()
        cmd = [
            soffice,
            "--headless",
            f"-env:UserInstallation={profile_uri}",
            "--convert-to",
            target_ext,
            "--outdir",
            str(out_dir),
            str(input_path),
        ]
        result = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=settings.libreoffice_timeout_seconds,
            check=False,
        )
        expected = out_dir / f"{input_path.stem}.{target_ext}"
        if result.returncode == 0 and expected.exists() and expected.stat().st_size > 0:
            final_path = make_temp_path(suffix=f".{target_ext}")
            expected.replace(final_path)
            return final_path
        return None
    except Exception:
        return None
    finally:
        cleanup_paths([out_dir, profile_dir])


def _escape(text: str) -> str:
    return saxutils.escape(text or "").replace("\n", "<br/>")


def _docx_to_pdf_fallback(input_path: Path) -> Path:
    from docx import Document

    try:
        document = Document(str(input_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid DOCX file: {exc}") from exc

    out_path = make_temp_path(suffix=".pdf")
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    body_style = ParagraphStyle(
        "DocxBody",
        parent=styles["Normal"],
        fontSize=10.5,
        leading=14.5,
        spaceAfter=6,
        textColor=colors.HexColor("#1f2937"),
    )
    h1_style = ParagraphStyle(
        "DocxH1",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        spaceBefore=12,
        spaceAfter=8,
        textColor=colors.HexColor("#0f172a"),
    )
    h2_style = ParagraphStyle(
        "DocxH2",
        parent=styles["Heading2"],
        fontSize=14,
        leading=18,
        spaceBefore=10,
        spaceAfter=6,
        textColor=colors.HexColor("#1e2a5e"),
    )
    h3_style = ParagraphStyle(
        "DocxH3",
        parent=styles["Heading3"],
        fontSize=12,
        leading=15,
        spaceBefore=8,
        spaceAfter=4,
        textColor=colors.HexColor("#334155"),
    )
    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=9,
        leading=11.5,
        textColor=colors.HexColor("#1f2937"),
    )

    story = []

    def render_runs(para) -> str:
        chunks = []
        for run in para.runs:
            txt = _escape(run.text)
            if not txt:
                continue
            if run.bold:
                txt = f"<b>{txt}</b>"
            if run.italic:
                txt = f"<i>{txt}</i>"
            if run.underline:
                txt = f"<u>{txt}</u>"
            chunks.append(txt)
        return "".join(chunks) or _escape(para.text)

    # Preserve document order of paragraphs and tables
    from docx.document import Document as _DocxDoc
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.table import Table as DocxTable
    from docx.text.paragraph import Paragraph as DocxPara

    for child in document.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = DocxPara(child, document)
            text = para.text.strip()
            if not text:
                story.append(Spacer(1, 5))
                continue
            style_name = (para.style.name or "").lower()
            markup = render_runs(para)
            if "heading 1" in style_name or style_name == "title":
                story.append(Paragraph(markup, h1_style))
            elif "heading 2" in style_name or style_name == "subtitle":
                story.append(Paragraph(markup, h2_style))
            elif "heading" in style_name:
                story.append(Paragraph(markup, h3_style))
            elif "list" in style_name:
                story.append(Paragraph(f"&bull;&nbsp;{markup}", body_style))
            else:
                story.append(Paragraph(markup, body_style))
        elif isinstance(child, CT_Tbl):
            tbl = DocxTable(child, document)
            data = []
            for row in tbl.rows:
                data.append([Paragraph(_escape(c.text.strip()), table_cell_style) for c in row.cells])
            if data:
                col_count = max(len(r) for r in data)
                avail_w = A4[0] - 36 * mm
                col_w = avail_w / max(1, col_count)
                rl_table = Table(data, colWidths=[col_w] * col_count, repeatRows=1)
                rl_table.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1e2a5e")),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                            ("VALIGN", (0, 0), (-1, -1), "TOP"),
                            ("PADDING", (0, 0), (-1, -1), 5),
                        ]
                    )
                )
                story.append(Spacer(1, 6))
                story.append(rl_table)
                story.append(Spacer(1, 8))

    if not story:
        story.append(Paragraph("(Empty document)", body_style))

    doc.build(story)
    return out_path


def word_to_pdf(input_path: Path) -> Tuple[Path, str, dict]:
    lo_path = _convert_with_libreoffice(input_path, "pdf")
    if lo_path:
        return lo_path, "application/pdf", {"engine": "libreoffice"}

    if input_path.suffix.lower() == ".doc":
        raise HTTPException(
            status_code=503,
            detail=(
                "Converting legacy .doc files requires LibreOffice to be installed on the server. "
                "Please save as .docx or install LibreOffice."
            ),
        )

    out_path = _docx_to_pdf_fallback(input_path)
    return out_path, "application/pdf", {"engine": "python-docx + reportlab"}


def _excel_to_pdf_fallback(input_path: Path) -> Path:
    from openpyxl import load_workbook

    ext = input_path.suffix.lower()
    sheets_data = []
    if ext == ".csv":
        raw = input_path.read_text(encoding="utf-8", errors="replace")
        reader = csv.reader(io.StringIO(raw))
        rows = [r for r in reader]
        sheets_data.append((input_path.stem, rows))
    else:
        try:
            wb = load_workbook(str(input_path), data_only=True)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Invalid Excel file: {exc}") from exc
        for name in wb.sheetnames:
            ws = wb[name]
            rows = []
            for row in ws.iter_rows(values_only=True):
                vals = ["" if v is None else str(v) for v in row]
                if any(vals):
                    rows.append(vals)
            sheets_data.append((name, rows))

    page_size = landscape(A4)
    out_path = make_temp_path(suffix=".pdf")
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=page_size,
        leftMargin=12 * mm,
        rightMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "SheetTitle",
        parent=styles["Heading2"],
        fontSize=13,
        textColor=colors.HexColor("#1e2a5e"),
        spaceAfter=6,
    )
    cell_style = ParagraphStyle(
        "Cell",
        parent=styles["Normal"],
        fontSize=7.5,
        leading=9.5,
    )
    hdr_style = ParagraphStyle(
        "HdrCell",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story = []
    avail_w = page_size[0] - 24 * mm
    for idx, (sheet_name, rows) in enumerate(sheets_data):
        if idx > 0:
            story.append(PageBreak())
        story.append(Paragraph(_escape(sheet_name), title_style))
        if not rows:
            story.append(Paragraph("(Empty sheet)", cell_style))
            continue

        max_cols = min(20, max(len(r) for r in rows))
        padded = []
        for r_idx, row in enumerate(rows[:500]):
            r_slice = (row + [""] * max_cols)[:max_cols]
            st = hdr_style if r_idx == 0 else cell_style
            padded.append([Paragraph(_escape(val), st) for val in r_slice])

        col_w = avail_w / max(1, max_cols)
        tbl = Table(padded, colWidths=[col_w] * max_cols, repeatRows=1)
        tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e2a5e")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                    ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("PADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(tbl)

    if not story:
        story.append(Paragraph("(Empty workbook)", cell_style))

    doc.build(story)
    return out_path


def excel_to_pdf(input_path: Path) -> Tuple[Path, str, dict]:
    lo_path = _convert_with_libreoffice(input_path, "pdf")
    if lo_path:
        return lo_path, "application/pdf", {"engine": "libreoffice"}

    if input_path.suffix.lower() == ".xls":
        raise HTTPException(
            status_code=503,
            detail=(
                "Converting legacy .xls files requires LibreOffice to be installed on the server. "
                "Please save as .xlsx or install LibreOffice."
            ),
        )

    out_path = _excel_to_pdf_fallback(input_path)
    return out_path, "application/pdf", {"engine": "openpyxl + reportlab"}


def _pptx_to_pdf_fallback(input_path: Path) -> Path:
    try:
        from pptx import Presentation
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="python-pptx is not installed. Install it with: pip install python-pptx",
        ) from exc

    try:
        prs = Presentation(str(input_path))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Invalid PPTX file: {exc}") from exc

    page_size = landscape(A4)
    out_path = make_temp_path(suffix=".pdf")
    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=page_size,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    slide_badge_style = ParagraphStyle(
        "SlideBadge",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6d28d9"),
        spaceAfter=4,
    )
    title_style = ParagraphStyle(
        "SlideTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=colors.HexColor("#1e2a5e"),
        spaceAfter=10,
    )
    body_style = ParagraphStyle(
        "SlideBody",
        parent=styles["Normal"],
        fontSize=11.5,
        leading=16,
        spaceAfter=6,
        textColor=colors.HexColor("#1f2937"),
    )

    story = []
    temp_images = []
    try:
        for idx, slide in enumerate(prs.slides, start=1):
            if idx > 1:
                story.append(PageBreak())
            story.append(Paragraph(f"SLIDE {idx} OF {len(prs.slides)}", slide_badge_style))
            title_text = slide.shapes.title.text.strip() if slide.shapes.title and slide.shapes.title.has_text_frame else ""
            if title_text:
                story.append(Paragraph(_escape(title_text), title_style))

            for shape in slide.shapes:
                if slide.shapes.title and shape == slide.shapes.title:
                    continue
                if shape.has_text_frame:
                    for para in shape.text_frame.paragraphs:
                        txt = para.text.strip()
                        if txt:
                            prefix = "&bull;&nbsp;" if para.level > 0 else ""
                            story.append(Paragraph(f"{prefix}{_escape(txt)}", body_style))
                elif shape.has_table:
                    data = []
                    for row in shape.table.rows:
                        data.append([Paragraph(_escape(c.text.strip()), body_style) for c in row.cells])
                    if data:
                        cols = max(len(r) for r in data)
                        t = Table(data, colWidths=[(page_size[0] - 40 * mm) / max(1, cols)] * cols)
                        t.setStyle(
                            TableStyle(
                                [
                                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2ff")),
                                    ("PADDING", (0, 0), (-1, -1), 5),
                                ]
                            )
                        )
                        story.append(Spacer(1, 6))
                        story.append(t)
                        story.append(Spacer(1, 6))
                elif shape.shape_type == 13:  # PICTURE
                    try:
                        img_bytes = shape.image.blob
                        ext = f".{shape.image.ext or 'png'}"
                        tmp_img = make_temp_path(suffix=ext)
                        tmp_img.write_bytes(img_bytes)
                        temp_images.append(tmp_img)
                        rl_img = RLImage(str(tmp_img))
                        max_w = page_size[0] - 60 * mm
                        max_h = 85 * mm
                        scale = min(max_w / max(1, rl_img.imageWidth), max_h / max(1, rl_img.imageHeight), 1.0)
                        rl_img.drawWidth = rl_img.imageWidth * scale
                        rl_img.drawHeight = rl_img.imageHeight * scale
                        story.append(Spacer(1, 6))
                        story.append(rl_img)
                    except Exception:
                        pass

        if not story:
            story.append(Paragraph("(Empty presentation)", body_style))
        doc.build(story)
    finally:
        cleanup_paths(temp_images)

    return out_path


def ppt_to_pdf(input_path: Path) -> Tuple[Path, str, dict]:
    lo_path = _convert_with_libreoffice(input_path, "pdf")
    if lo_path:
        return lo_path, "application/pdf", {"engine": "libreoffice"}

    if input_path.suffix.lower() == ".ppt":
        raise HTTPException(
            status_code=503,
            detail=(
                "Converting legacy .ppt files requires LibreOffice to be installed on the server. "
                "Please save as .pptx or install LibreOffice."
            ),
        )

    out_path = _pptx_to_pdf_fallback(input_path)
    return out_path, "application/pdf", {"engine": "python-pptx + reportlab"}


def txt_to_pdf(
    text: str,
    title: str = "",
    font_size: int = 11,
    page_size: str = "a4",
) -> Tuple[Path, str, dict]:
    from reportlab.lib.pagesizes import LETTER

    ps = LETTER if page_size.lower() == "letter" else A4
    font_size = max(8, min(20, int(font_size)))
    out_path = make_temp_path(suffix=".pdf")

    doc = SimpleDocTemplate(
        str(out_path),
        pagesize=ps,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "TxtTitle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        spaceAfter=10,
        textColor=colors.HexColor("#1e2a5e"),
    )
    body_style = ParagraphStyle(
        "TxtBody",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=font_size,
        leading=font_size * 1.4,
        spaceAfter=5,
        textColor=colors.HexColor("#1f2937"),
    )

    story = []
    if title.strip():
        story.append(Paragraph(_escape(title.strip()), title_style))

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    paragraphs = normalized.split("\n")
    for line in paragraphs:
        if not line.strip():
            story.append(Spacer(1, font_size * 0.6))
        else:
            story.append(Paragraph(_escape(line), body_style))

    if not story:
        story.append(Paragraph("(Empty text)", body_style))

    def _add_page_num(canvas, doc_obj):
        canvas.saveState()
        canvas.setFont("Helvetica", 8.5)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawRightString(ps[0] - 18 * mm, 10 * mm, f"Page {doc_obj.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=_add_page_num, onLaterPages=_add_page_num)
    return out_path, "application/pdf", {"engine": "reportlab"}


def doc_pdf_to_word(pdf_path: Path) -> Tuple[Path, str, dict]:
    return pdf_to_word(pdf_path)


def doc_pdf_to_excel(pdf_path: Path) -> Tuple[Path, str, dict]:
    return pdf_to_excel(pdf_path)


def doc_pdf_to_jpg(pdf_path: Path, dpi: int = 150, pages_spec: str = "", base_name: str = "page"):
    return pdf_to_images(pdf_path, image_format="jpeg", dpi=dpi, pages_spec=pages_spec, base_name=base_name)
