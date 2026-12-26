import io
import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402

client = TestClient(app)


def _png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _jpg_bytes(img: Image.Image, quality: int = 60) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def test_purple_circular_company_seal_precision():
    """Purple circular seal: outer bg & inner center transparent, purple ink & thin ring preserved."""
    img = Image.new("RGB", (500, 500), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((55, 55, 445, 445), outline=(109, 40, 217), width=14)
    d.ellipse((110, 110, 390, 390), outline=(124, 58, 237), width=4)  # thin inner ring
    d.rectangle((230, 230, 270, 270), fill=(91, 33, 182))  # center mark

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("purple_seal.png", _png_bytes(img), "image/png")},
        data={
            "content_type": "logo_signature",
            "remove_interior": "true",
            "decontaminate": "true",
            "tolerance": "34",
            "edge_smooth": "1",
        },
    )
    assert r.status_code == 200
    assert r.headers["x-image-width"] == "500"
    assert r.headers["x-image-height"] == "500"

    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[10, 10, 3] == 0        # Outer background transparent
    assert rgba[180, 250, 3] == 0      # Inner circular white space REMOVED!
    assert rgba[62, 250, 3] > 235      # Thick purple ring preserved!
    assert rgba[112, 250, 3] > 200     # Thin 4px inner purple ring preserved!
    assert rgba[250, 250, 3] > 235     # Center purple emblem preserved!


def test_black_handwritten_signature_thin_strokes():
    """Black signature with 2px thin strokes & closed loop on slightly off-white paper."""
    img = Image.new("RGB", (520, 220), (246, 245, 242))
    d = ImageDraw.Draw(img)
    # Closed cursive loop with 2px thin ink stroke
    d.ellipse((80, 50, 180, 150), outline=(22, 24, 28), width=3)
    d.line((175, 130, 440, 80), fill=(22, 24, 28), width=2)

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("black_sig.png", _png_bytes(img), "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "true", "tolerance": "32"},
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[10, 10, 3] == 0        # Paper background transparent
    assert rgba[100, 130, 3] == 0      # Loop interior transparent
    assert rgba[51, 130, 3] > 220      # Top edge of thin loop preserved!
    # Check thin 2px diagonal tail stroke has strong opaque pixels
    tail_band = rgba[75:135, 180:435, 3]
    assert np.count_nonzero(tail_band > 200) > 150


def test_blue_ink_signature_on_cream_paper():
    """Medium-light blue ballpoint signature on cream scanned paper."""
    img = Image.new("RGB", (480, 200), (242, 238, 224))
    d = ImageDraw.Draw(img)
    d.ellipse((70, 45, 170, 145), outline=(45, 95, 210), width=4)
    d.line((165, 120, 420, 75), fill=(45, 95, 210), width=3)

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("blue_sig.png", _png_bytes(img), "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "true", "tolerance": "36"},
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[5, 5, 3] == 0          # Cream paper removed
    assert rgba[95, 120, 3] == 0       # Loop interior removed
    assert rgba[47, 120, 3] > 220      # Blue ink stroke preserved!
    assert rgba[47, 120, 2] > rgba[47, 120, 0] + 60  # Blue color preserved accurately!


def test_logo_with_white_internal_spaces_both_modes():
    """Verify remove_interior=false preserves interior, remove_interior=true clears it."""
    img = Image.new("RGB", (400, 400), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((60, 60, 340, 340), radius=40, fill=(30, 42, 94))
    d.ellipse((130, 130, 270, 270), fill=(255, 255, 255))
    data = _png_bytes(img)

    # Outer only -> inner white emblem stays opaque
    r_keep = client.post(
        "/api/images/remove-background",
        files={"file": ("logo.png", data, "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "false"},
    )
    assert r_keep.status_code == 200
    rgba_keep = np.array(Image.open(io.BytesIO(r_keep.content)).convert("RGBA"))
    assert rgba_keep[10, 10, 3] == 0
    assert rgba_keep[200, 200, 3] == 255

    # Remove interior -> inner white hole becomes transparent
    r_clear = client.post(
        "/api/images/remove-background",
        files={"file": ("logo.png", data, "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "true"},
    )
    assert r_clear.status_code == 200
    rgba_clear = np.array(Image.open(io.BytesIO(r_clear.content)).convert("RGBA"))
    assert rgba_clear[10, 10, 3] == 0
    assert rgba_clear[200, 200, 3] == 0
    assert rgba_clear[90, 200, 3] > 235  # Navy border preserved


def test_text_based_logo_letter_gaps_removed():
    """Text logo 'O A B': interior counters inside letters cleared while strokes stay sharp."""
    img = Image.new("RGB", (520, 180), (255, 255, 255))
    d = ImageDraw.Draw(img)
    # Draw crisp geometric letter 'O' and 'A' shapes so pixel checks are deterministic across OS fonts
    d.ellipse((40, 30, 170, 150), outline=(25, 35, 80), width=18)
    d.polygon([(260, 30), (330, 150), (305, 150), (260, 68), (215, 150), (190, 150)], fill=(124, 58, 237))
    d.rectangle((220, 105, 300, 122), fill=(124, 58, 237))
    # Also draw small font text on the right
    font = ImageFont.load_default()
    d.text((350, 82), "PRO", fill=(30, 42, 94), font=font)

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("text_logo.png", _png_bytes(img), "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "true", "tolerance": "30"},
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[5, 5, 3] == 0          # Outer bg transparent
    assert rgba[90, 105, 3] == 0       # Inside letter 'O' transparent!
    assert rgba[92, 260, 3] == 0       # Inside upper triangle of 'A' transparent!
    assert rgba[38, 105, 3] > 235      # 'O' top stroke preserved
    assert rgba[112, 260, 3] > 235     # 'A' crossbar preserved


def test_multicolor_complex_logo():
    """Complex multi-color logo (purple, blue, red, gold, black) on white background."""
    img = Image.new("RGB", (420, 420), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((40, 40, 220, 220), fill=(109, 40, 217))   # purple
    d.ellipse((200, 40, 380, 220), fill=(37, 99, 235))   # blue
    d.ellipse((40, 200, 220, 380), fill=(220, 38, 38))   # red
    d.ellipse((200, 200, 380, 380), fill=(234, 179, 8))  # gold
    d.ellipse((150, 150, 270, 270), fill=(255, 255, 255))  # central white gap

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("multi_logo.png", _png_bytes(img), "image/png")},
        data={"content_type": "logo_signature", "remove_interior": "true", "decontaminate": "true"},
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[10, 10, 3] == 0
    assert rgba[210, 210, 3] == 0      # Center white hole removed
    assert rgba[100, 100, 3] > 240     # Purple preserved
    assert rgba[100, 320, 3] > 240     # Blue preserved
    assert rgba[320, 100, 3] > 240     # Red preserved
    assert rgba[320, 320, 3] > 240     # Gold preserved


def test_low_res_scanned_stamp_with_shadow_and_jpeg_noise():
    """Low-res (280x180) JPEG scan with uneven grey shadow gradient & purple ink stamp."""
    h, w = 180, 280
    # Smooth uneven lighting gradient (242 on left -> 198 grey shadow on right!)
    x_grad = np.linspace(242, 198, w, dtype=np.uint8)
    bg = np.repeat(x_grad[None, :, None], h, axis=0)
    bg = np.repeat(bg, 3, axis=2)
    img = Image.fromarray(bg, mode="RGB")
    d = ImageDraw.Draw(img)
    d.ellipse((70, 25, 210, 155), outline=(112, 48, 160), width=5)
    d.rectangle((128, 78, 152, 102), fill=(112, 48, 160))

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("scan.jpg", _jpg_bytes(img, quality=58), "image/jpeg")},
        data={"content_type": "logo_signature", "remove_interior": "true", "tolerance": "36"},
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba.shape == (h, w, 4)
    # BOTH bright left corner AND shadowed right corner must be transparent!
    assert rgba[10, 10, 3] == 0
    assert rgba[10, w - 10, 3] == 0
    # Center paper inside purple ring must be transparent!
    assert rgba[55, 140, 3] == 0
    # Purple stamp ink must remain opaque!
    assert rgba[27, 140, 3] > 180
    assert rgba[90, 140, 3] > 220


def test_eyedropper_color_removal_mode():
    """Remove a specific green-screen/cream background color via color_remove mode."""
    img = Image.new("RGB", (320, 320), (225, 240, 210))  # custom pastel green bg
    d = ImageDraw.Draw(img)
    d.ellipse((70, 70, 250, 250), fill=(30, 42, 94))
    d.ellipse((125, 125, 195, 195), fill=(225, 240, 210))

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("custom_bg.png", _png_bytes(img), "image/png")},
        data={
            "content_type": "color_remove",
            "target_color": "#e1f0d2",
            "tolerance": "26",
            "decontaminate": "true",
        },
    )
    assert r.status_code == 200
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[10, 10, 3] == 0
    assert rgba[160, 160, 3] == 0
    assert rgba[100, 160, 3] > 235


def test_advanced_precision_hybrid_mode():
    """Hybrid AI + GrabCut + LAB ink rescue preserves thin purple seal & clears center."""
    img = Image.new("RGB", (380, 380), (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((55, 55, 325, 325), outline=(109, 40, 217), width=12)
    d.ellipse((105, 105, 275, 275), outline=(37, 99, 235), width=4)

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("hybrid_seal.png", _png_bytes(img), "image/png")},
        data={
            "content_type": "precision",
            "model": "u2netp",
            "remove_interior": "true",
            "use_grabcut": "true",
            "decontaminate": "true",
            "tolerance": "34",
        },
    )
    assert r.status_code == 200
    assert "hybrid" in r.headers["x-engine-mode"]
    rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert rgba[10, 10, 3] == 0
    assert rgba[190, 190, 3] == 0      # Inner white center removed
    assert rgba[60, 190, 3] > 220      # Outer purple ring preserved
    assert rgba[107, 190, 3] > 180     # Thin inner blue ring rescued & preserved!
