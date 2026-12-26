import io
import json
import sys
import zipfile
from pathlib import Path

import fitz
import pytest
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import Workbook
from PIL import Image
from pptx import Presentation

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402

client = TestClient(app)


def _make_image_bytes(fmt="PNG", size=(240, 180), color=(63, 88, 245)) -> bytes:
    buf = io.BytesIO()
    mode = "RGBA" if fmt == "PNG" else "RGB"
    img = Image.new(mode, size, color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_pdf_bytes(pages=2, text_prefix="ToolBox Pro Page", with_table=False) -> bytes:
    doc = fitz.open()
    for i in range(1, pages + 1):
        page = doc.new_page(width=595, height=842)
        page.insert_text((72, 72), f"{text_prefix} {i}", fontsize=16)
        if with_table and i == 1:
            # Draw a simple 2x2 grid table
            xs = [72, 220, 380]
            ys = [120, 150, 180]
            for x in xs:
                page.draw_line((x, ys[0]), (x, ys[-1]))
            for y in ys:
                page.draw_line((xs[0], y), (xs[-1], y))
            page.insert_text((80, 140), "Item", fontsize=11)
            page.insert_text((230, 140), "Price", fontsize=11)
            page.insert_text((80, 170), "Widget", fontsize=11)
            page.insert_text((230, 170), "42.00", fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.add_heading("ToolBox Pro Report", level=1)
    p = doc.add_paragraph("This is ")
    p.add_run("bold").bold = True
    p.add_run(" and ")
    p.add_run("italic").italic = True
    p.add_run(" text.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Col A"
    table.cell(0, 1).text = "Col B"
    table.cell(1, 0).text = "Val 1"
    table.cell(1, 1).text = "Val 2"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_xlsx_bytes() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Sales"
    ws.append(["Product", "Qty", "Revenue"])
    ws.append(["Pro Plan", 10, 490])
    ws.append(["Team Plan", 3, 297])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_pptx_bytes() -> bytes:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "ToolBox Pro Deck"
    slide.placeholders[1].text = "Slide bullet content"
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["engines"]["pillow"] is True
    assert body["engines"]["pymupdf"] is True
    assert body["engines"]["pypdf"] is True


# --- IMAGE TOOLS ---
def test_image_compress_convert_resize_crop_rotate_pdf():
    png = _make_image_bytes("PNG", (600, 400))

    r = client.post(
        "/api/images/compress",
        files={"file": ("photo.png", png, "image/png")},
        data={"quality": "70", "output_format": "webp"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/webp"
    assert len(r.content) > 0

    r = client.post(
        "/api/images/convert",
        files={"file": ("photo.png", png, "image/png")},
        data={"target_format": "jpg", "quality": "90"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"

    r = client.post(
        "/api/images/resize",
        files={"file": ("photo.png", png, "image/png")},
        data={"width": "300", "maintain_aspect": "true"},
    )
    assert r.status_code == 200
    assert r.headers["x-image-width"] == "300"
    assert r.headers["x-image-height"] == "200"

    r = client.post(
        "/api/images/crop",
        files={"file": ("photo.png", png, "image/png")},
        data={"x": "10", "y": "20", "width": "100", "height": "80"},
    )
    assert r.status_code == 200
    assert r.headers["x-image-width"] == "100"
    assert r.headers["x-image-height"] == "80"

    r = client.post(
        "/api/images/rotate",
        files={"file": ("photo.png", png, "image/png")},
        data={"angle": "90", "flip_horizontal": "true"},
    )
    assert r.status_code == 200
    assert r.headers["x-image-width"] == "400"
    assert r.headers["x-image-height"] == "600"

    r = client.post(
        "/api/images/to-pdf",
        files=[
            ("files", ("a.png", png, "image/png")),
            ("files", ("b.png", png, "image/png")),
        ],
        data={"page_size": "a4", "orientation": "auto"},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")
    assert r.headers["x-page-count"] == "2"


def test_image_validation_rejects_bad_ext():
    r = client.post(
        "/api/images/convert",
        files={"file": ("evil.exe", b"MZ1234", "application/octet-stream")},
        data={"target_format": "png"},
    )
    assert r.status_code == 400


# --- PDF TOOLS ---
def test_pdf_merge_split_compress_rotate_extract_images_word_excel():
    pdf2 = _make_pdf_bytes(2, "DocA", with_table=True)
    pdf3 = _make_pdf_bytes(3, "DocB")

    # Merge
    r = client.post(
        "/api/pdf/merge",
        files=[
            ("files", ("a.pdf", pdf2, "application/pdf")),
            ("files", ("b.pdf", pdf3, "application/pdf")),
        ],
    )
    assert r.status_code == 200
    assert r.headers["x-page-count"] == "5"
    merged = r.content

    # Split all -> zip of 5
    r = client.post(
        "/api/pdf/split",
        files={"file": ("merged.pdf", merged, "application/pdf")},
        data={"mode": "all"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"
    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        assert len(zf.namelist()) == 5

    # Split custom ranges -> zip of 2
    r = client.post(
        "/api/pdf/split",
        files={"file": ("merged.pdf", merged, "application/pdf")},
        data={"mode": "ranges", "ranges": "1-2,3-5"},
    )
    assert r.status_code == 200
    assert r.headers["x-parts-count"] == "2"

    # Compress
    r = client.post(
        "/api/pdf/compress",
        files={"file": ("merged.pdf", merged, "application/pdf")},
        data={"level": "medium"},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")

    # Rotate
    r = client.post(
        "/api/pdf/rotate",
        files={"file": ("merged.pdf", merged, "application/pdf")},
        data={"angle": "90", "pages": "1,3"},
    )
    assert r.status_code == 200
    assert r.headers["x-rotated-pages"] == "2"

    # Extract
    r = client.post(
        "/api/pdf/extract-pages",
        files={"file": ("merged.pdf", merged, "application/pdf")},
        data={"pages": "2,4-5"},
    )
    assert r.status_code == 200
    assert r.headers["x-extracted-pages"] == "3"

    # PDF to images
    r = client.post(
        "/api/pdf/to-images",
        files={"file": ("a.pdf", pdf2, "application/pdf")},
        data={"image_format": "png", "dpi": "100"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/zip"

    # PDF to Word
    r = client.post(
        "/api/pdf/to-word",
        files={"file": ("a.pdf", pdf2, "application/pdf")},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"PK")  # valid DOCX zip container

    # PDF to Excel
    r = client.post(
        "/api/pdf/to-excel",
        files={"file": ("a.pdf", pdf2, "application/pdf")},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"PK")  # valid XLSX zip container


# --- DOCUMENT CONVERTERS ---
def test_document_converters():
    docx = _make_docx_bytes()
    r = client.post(
        "/api/documents/word-to-pdf",
        files={"file": ("sample.docx", docx, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")

    xlsx = _make_xlsx_bytes()
    r = client.post(
        "/api/documents/excel-to-pdf",
        files={"file": ("sales.xlsx", xlsx, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")

    pptx = _make_pptx_bytes()
    r = client.post(
        "/api/documents/ppt-to-pdf",
        files={"file": ("deck.pptx", pptx, "application/vnd.openxmlformats-officedocument.presentationml.presentation")},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")

    r = client.post(
        "/api/documents/txt-to-pdf",
        data={"text": "Hello ToolBox Pro!\nLine two here.", "title": "My Note"},
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF-")

    pdf = _make_pdf_bytes(1, "JPG export")
    r = client.post(
        "/api/documents/pdf-to-jpg",
        files={"file": ("one.pdf", pdf, "application/pdf")},
        data={"dpi": "100"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/jpeg"


# --- FILE TOOLS ---
def test_file_tools():
    # ZIP Create + Inspect + Extract Entry
    r = client.post(
        "/api/files/zip-create",
        files=[
            ("files", ("hello.txt", b"hello world", "text/plain")),
            ("files", ("data.json", b'{"ok":true}', "application/json")),
        ],
        data={"archive_name": "bundle.zip"},
    )
    assert r.status_code == 200
    zbytes = r.content

    r = client.post(
        "/api/files/zip-inspect",
        files={"file": ("bundle.zip", zbytes, "application/zip")},
    )
    assert r.status_code == 200
    assert r.json()["entry_count"] == 2

    r = client.post(
        "/api/files/zip-extract-entry",
        files={"file": ("bundle.zip", zbytes, "application/zip")},
        data={"entry_name": "hello.txt"},
    )
    assert r.status_code == 200
    assert r.content == b"hello world"

    # File Size Check
    r = client.post(
        "/api/files/size-check",
        files={"file": ("pic.png", _make_image_bytes(), "image/png")},
    )
    assert r.status_code == 200
    assert r.json()["mime_type"] == "image/png"
    assert len(r.json()["sha256"]) == 64

    # QR Code
    r = client.post("/api/files/qr-code", json={"data": "https://example.com", "output_format": "png"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"

    # Barcode
    r = client.post("/api/files/barcode", json={"data": "TOOLBOX123", "barcode_type": "code128", "output_format": "png"})
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"

    # JSON Formatter
    r = client.post("/api/files/json-format", json={"raw_json": '{"b":1,"a":2}', "sort_keys": True})
    assert r.status_code == 200
    assert r.json()["valid"] is True
    assert list(json.loads(r.json()["formatted"]).keys()) == ["a", "b"]

    # Base64 Encode & Decode
    enc = client.post("/api/files/base64-encode-text", json={"text": "ToolBox Pro!"}).json()["encoded"]
    dec = client.post("/api/files/base64-decode-text", json={"text": enc}).json()["decoded_text"]
    assert dec == "ToolBox Pro!"


# --- TEXT TOOLS ---
def test_text_tools():
    wc = client.post("/api/text/word-count", json={"text": "Hello world. Hello ToolBox Pro!"}).json()
    assert wc["words"] == 5
    assert wc["sentences"] == 2

    cc = client.post("/api/text/char-count", json={"text": "Ab1! "}).json()
    assert cc["letters"] == 2
    assert cc["digits"] == 1
    assert cc["symbols"] == 1
    assert cc["spaces"] == 1

    assert client.post("/api/text/case-convert", json={"text": "hello world", "mode": "camel"}).json()["result"] == "helloWorld"
    assert client.post("/api/text/case-convert", json={"text": "helloWorld", "mode": "snake"}).json()["result"] == "hello_world"

    cmp = client.post("/api/text/compare", json={"text_a": "a\nb\nc", "text_b": "a\nX\nc"}).json()
    assert cmp["unchanged_lines"] == 2
    assert cmp["added_lines"] == 1

    dedup = client.post("/api/text/remove-duplicates", json={"text": "apple\nbanana\napple\ncherry"}).json()
    assert dedup["removed_lines"] == 1
    assert dedup["unique_lines"] == 3

    cl = client.post(
        "/api/text/clean",
        json={"text": "<p>Hello   world</p> https://x.com", "strip_html": True, "remove_urls": True},
    ).json()
    assert cl["result"] == "Hello world"

    lorem = client.post("/api/text/lorem-ipsum", json={"count": 2, "unit": "paragraphs"}).json()
    assert lorem["text"].startswith("Lorem ipsum")


# --- PRODUCTIVITY TOOLS ---
def test_productivity_tools():
    pw = client.post("/api/productivity/password", json={"length": 20, "quantity": 3}).json()
    assert len(pw["passwords"]) == 3
    assert all(len(p) == 20 for p in pw["passwords"])

    age = client.post("/api/productivity/age", json={"birth_date": "2000-01-01", "reference_date": "2026-01-01"}).json()
    assert age["years"] == 26
    assert age["zodiac"] == "Capricorn"

    dd = client.post("/api/productivity/date-diff", json={"start_date": "2026-01-01", "end_date": "2026-01-11"}).json()
    assert dd["total_days"] == 10

    da = client.post("/api/productivity/date-add", json={"start_date": "2026-01-01", "operation": "add", "days": 10}).json()
    assert da["result_date"] == "2026-01-11"

    pct = client.post("/api/productivity/percentage", json={"mode": "of", "value_a": 20, "value_b": 150}).json()
    assert pct["result"] == 30.0

    gst = client.post("/api/productivity/gst", json={"amount": 1000, "rate": 18, "mode": "exclusive"}).json()
    assert gst["total_amount"] == 1180.0
    assert gst["cgst"] == 90.0

    gst_inc = client.post("/api/productivity/gst", json={"amount": 1180, "rate": 18, "mode": "inclusive"}).json()
    assert gst_inc["base_amount"] == 1000.0

    units = client.post("/api/productivity/unit-convert", json={"category": "temperature", "value": 0, "from_unit": "c", "to_unit": "f"}).json()
    assert units["result"] == 32.0
