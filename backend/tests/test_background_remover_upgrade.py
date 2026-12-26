import io
import json
import sys
from pathlib import Path

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.main import app  # noqa: E402

client = TestClient(app)


def _to_png_bytes(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _make_circular_seal(size=(500, 500)) -> bytes:
    """Red circular official seal on white paper with enclosed white center and inner emblem."""
    img = Image.new("RGB", size, (255, 255, 255))
    d = ImageDraw.Draw(img)
    cx, cy = size[0] // 2, size[1] // 2
    # Outer thick ring
    d.ellipse((cx - 190, cy - 190, cx + 190, cy + 190), outline=(185, 28, 28), width=18)
    # Inner concentric ring
    d.ellipse((cx - 135, cy - 135, cx + 135, cy + 135), outline=(185, 28, 28), width=10)
    # Small blue star/dot emblem off-center inside inner ring
    d.rectangle((cx - 18, cy - 18, cx + 18, cy + 18), fill=(185, 28, 28))
    return _to_png_bytes(img)


def _make_rectangular_stamp(size=(520, 280)) -> bytes:
    """Blue rectangular stamp with two enclosed white compartments (left & right)."""
    img = Image.new("RGB", size, (250, 250, 248))
    d = ImageDraw.Draw(img)
    d.rectangle((60, 50, 460, 230), outline=(25, 55, 165), width=14)
    # Vertical divider creating two separate enclosed interior compartments
    d.line((260, 50, 260, 230), fill=(25, 55, 165), width=12)
    return _to_png_bytes(img)


def _make_signature_with_loop(size=(500, 260)) -> bytes:
    """Dark ink signature containing a large closed loop."""
    img = Image.new("RGB", size, (252, 252, 250))
    d = ImageDraw.Draw(img)
    # Large cursive loop
    d.ellipse((110, 60, 270, 200), outline=(20, 24, 38), width=10)
    # Signature tail stroke
    d.line((265, 160, 410, 120), fill=(20, 24, 38), width=8)
    return _to_png_bytes(img)


def _make_hollow_logo(size=(440, 440)) -> bytes:
    """Purple/navy donut logo with bright white enclosed hollow center."""
    img = Image.new("RGB", size, (255, 255, 255))
    d = ImageDraw.Draw(img)
    d.ellipse((70, 70, 370, 370), fill=(30, 42, 94))
    d.ellipse((150, 150, 290, 290), fill=(255, 255, 255))
    return _to_png_bytes(img)


def test_circular_seal_full_workflow():
    seal_bytes = _make_circular_seal()

    # Step 1: Remove outer background
    r = client.post(
        "/api/images/remove-background",
        files={"file": ("company_seal.png", seal_bytes, "image/png")},
        data={"content_type": "stamp", "bg_color": "transparent", "edge_smooth": "1", "tolerance": "34"},
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/png"
    assert r.headers["x-image-width"] == "500"
    assert r.headers["x-image-height"] == "500"
    assert int(r.headers["x-interior-regions"]) >= 1

    ai_rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert ai_rgba.shape == (500, 500, 4)
    # Corners (outer background) must be transparent
    assert ai_rgba[5, 5, 3] == 0
    assert ai_rgba[5, 495, 3] == 0
    # Outer red ring pixel (top of ring: x=250, y=68) must be preserved opaque
    assert ai_rgba[68, 250, 3] > 220
    # Inner white center (x=250, y=180) must NOT be automatically erased!
    assert ai_rgba[180, 250, 3] > 220

    # Step 2: Detect enclosed interior regions
    det = client.post(
        "/api/images/detect-interior-regions",
        files={
            "file": ("current.png", r.content, "image/png"),
            "original_file": ("company_seal.png", seal_bytes, "image/png"),
        },
        data={"tolerance": "36", "min_area": "80"},
    )
    assert det.status_code == 200
    regions = det.json()["regions"]
    assert len(regions) >= 1
    inner_region = regions[0]
    sx, sy = inner_region["seed_x"], inner_region["seed_y"]
    assert 0 <= sx < 500 and 0 <= sy < 500
    assert ai_rgba[sy, sx, 3] > 200  # seed is inside an opaque enclosed region

    # Step 3: User selects detected region and applies Magic Eraser (OpenCV flood fill)
    erased = client.post(
        "/api/images/magic-erase",
        files={
            "file": ("current.png", r.content, "image/png"),
            "original_file": ("company_seal.png", seal_bytes, "image/png"),
        },
        data={
            "regions": json.dumps([{"x": sx, "y": sy, "tolerance": 28, "contiguous": True, "mode": "erase"}]),
            "edge_feather": "1",
        },
    )
    assert erased.status_code == 200
    assert erased.headers["x-image-width"] == "500"
    assert erased.headers["x-image-height"] == "500"
    assert int(erased.headers["x-pixels-removed"]) > 5000

    final_rgba = np.array(Image.open(io.BytesIO(erased.content)).convert("RGBA"))
    # Clicked interior region is now transparent
    assert final_rgba[sy, sx, 3] == 0
    # Red seal ring & center emblem remain intact!
    assert final_rgba[68, 250, 3] > 220
    assert final_rgba[250, 250, 3] > 220


def test_rectangular_stamp_selective_compartment_removal():
    stamp_bytes = _make_rectangular_stamp()

    r = client.post(
        "/api/images/remove-background",
        files={"file": ("stamp.png", stamp_bytes, "image/png")},
        data={"content_type": "auto", "bg_color": "transparent"},
    )
    assert r.status_code == 200
    ai_rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert ai_rgba[5, 5, 3] == 0  # Outer paper removed
    assert ai_rgba[140, 160, 3] == 255  # Left compartment kept
    assert ai_rgba[140, 360, 3] == 255  # Right compartment kept

    # Erase ONLY the left compartment (x=160, y=140)
    erased = client.post(
        "/api/images/magic-erase",
        files={"file": ("stamp_no_bg.png", r.content, "image/png")},
        data={"regions": json.dumps([{"x": 160, "y": 140, "tolerance": 25, "contiguous": True}])},
    )
    assert erased.status_code == 200
    out_rgba = np.array(Image.open(io.BytesIO(erased.content)).convert("RGBA"))
    assert out_rgba[140, 160, 3] == 0      # Left compartment removed!
    assert out_rgba[140, 360, 3] == 255    # Right compartment PRESERVED!
    assert out_rgba[140, 260, 3] > 220     # Blue divider PRESERVED!


def test_signature_loop_and_restore():
    sig_bytes = _make_signature_with_loop()
    r = client.post(
        "/api/images/remove-background",
        files={"file": ("signature.png", sig_bytes, "image/png")},
        data={"content_type": "stamp", "bg_color": "transparent"},
    )
    assert r.status_code == 200
    ai_rgba = np.array(Image.open(io.BytesIO(r.content)).convert("RGBA"))
    assert ai_rgba[10, 10, 3] == 0
    assert ai_rgba[130, 190, 3] == 255  # Inside closed loop kept initially

    # Erase inside loop
    erased = client.post(
        "/api/images/magic-erase",
        files={"file": ("sig.png", r.content, "image/png"), "original_file": ("signature.png", sig_bytes, "image/png")},
        data={"regions": json.dumps([{"x": 190, "y": 130, "tolerance": 25, "mode": "erase"}])},
    )
    assert erased.status_code == 200
    erased_rgba = np.array(Image.open(io.BytesIO(erased.content)).convert("RGBA"))
    assert erased_rgba[130, 190, 3] == 0

    # Restore inside loop from original
    restored = client.post(
        "/api/images/magic-erase",
        files={"file": ("sig.png", erased.content, "image/png"), "original_file": ("signature.png", sig_bytes, "image/png")},
        data={"regions": json.dumps([{"x": 190, "y": 130, "tolerance": 25, "mode": "restore"}])},
    )
    assert restored.status_code == 200
    restored_rgba = np.array(Image.open(io.BytesIO(restored.content)).convert("RGBA"))
    assert restored_rgba[130, 190, 3] == 255


def test_hollow_logo_rembg_or_auto_and_interior_erase():
    logo_bytes = _make_hollow_logo()
    # Test using real rembg path explicitly (content_type="general")
    r_ai = client.post(
        "/api/images/remove-background",
        files={"file": ("logo.png", logo_bytes, "image/png")},
        data={"content_type": "general", "model": "u2netp", "bg_color": "transparent"},
    )
    assert r_ai.status_code == 200
    assert "rembg" in r_ai.headers["x-engine-mode"]
    assert r_ai.headers["x-image-width"] == "440"
    assert r_ai.headers["x-image-height"] == "440"

    # Also test stamp/logo mode preserving exact hollow interior for user control
    r = client.post(
        "/api/images/remove-background",
        files={"file": ("logo.png", logo_bytes, "image/png")},
        data={"content_type": "stamp", "bg_color": "transparent"},
    )
    assert r.status_code == 200
    det = client.post(
        "/api/images/detect-interior-regions",
        files={"file": ("logo_no_bg.png", r.content, "image/png"), "original_file": ("logo.png", logo_bytes, "image/png")},
    )
    assert det.status_code == 200
    assert det.json()["count"] >= 1
    reg = det.json()["regions"][0]

    erased = client.post(
        "/api/images/magic-erase",
        files={"file": ("logo_no_bg.png", r.content, "image/png")},
        data={"regions": json.dumps([{"x": reg["seed_x"], "y": reg["seed_y"], "tolerance": 30}])},
    )
    assert erased.status_code == 200
    out_rgba = np.array(Image.open(io.BytesIO(erased.content)).convert("RGBA"))
    assert out_rgba[220, 220, 3] == 0    # Hollow center erased
    assert out_rgba[110, 220, 3] > 220   # Navy ring preserved


def test_magic_erase_validation_errors():
    logo_bytes = _make_hollow_logo()
    # Invalid JSON
    r = client.post(
        "/api/images/magic-erase",
        files={"file": ("logo.png", logo_bytes, "image/png")},
        data={"regions": "{bad-json"},
    )
    assert r.status_code == 400

    # Out-of-bounds coordinates
    r = client.post(
        "/api/images/magic-erase",
        files={"file": ("logo.png", logo_bytes, "image/png")},
        data={"regions": json.dumps([{"x": 9999, "y": -50, "tolerance": 25}])},
    )
    assert r.status_code == 400
