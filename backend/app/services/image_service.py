from pathlib import Path
from typing import List, Optional, Tuple
import threading

import cv2
import numpy as np
from fastapi import HTTPException
from PIL import Image, ImageOps

from app.config import get_settings
from app.services import bg_removal_engine
from app.utils.file_utils import make_temp_path

# Guard against decompression bombs
Image.MAX_IMAGE_PIXELS = get_settings().max_image_pixels

_rembg_lock = threading.Lock()
_rembg_sessions: dict = {}

FORMAT_TO_EXT = {
    "jpeg": ".jpg",
    "jpg": ".jpg",
    "png": ".png",
    "webp": ".webp",
    "bmp": ".bmp",
    "tiff": ".tiff",
    "gif": ".gif",
}

FORMAT_TO_PILLOW = {
    "jpeg": "JPEG",
    "jpg": "JPEG",
    "png": "PNG",
    "webp": "WEBP",
    "bmp": "BMP",
    "tiff": "TIFF",
    "gif": "GIF",
}

FORMAT_TO_MIME = {
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
    "bmp": "image/bmp",
    "tiff": "image/tiff",
    "gif": "image/gif",
}


def _open_image(path: Path) -> Image.Image:
    try:
        img = Image.open(path)
        img.load()
        img = ImageOps.exif_transpose(img)
        return img
    except Image.DecompressionBombError as exc:
        raise HTTPException(
            status_code=400, detail="Image dimensions exceed safe processing limits."
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid or corrupted image file: {exc}"
        ) from exc


def _flatten_alpha(img: Image.Image, bg_color: Tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        background = Image.new("RGB", rgba.size, bg_color)
        background.paste(rgba, mask=rgba.split()[3])
        return background
    return img.convert("RGB")


def _hex_to_rgb(color: str) -> Tuple[int, int, int]:
    cleaned = color.strip().lstrip("#")
    if len(cleaned) == 3:
        cleaned = "".join(ch * 2 for ch in cleaned)
    if len(cleaned) != 6:
        raise HTTPException(status_code=400, detail=f"Invalid hex color: '{color}'.")
    try:
        return (int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid hex color: '{color}'.") from exc


def _get_rembg_session(model_name: str):
    try:
        from rembg import new_session
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="rembg is not installed on the server. Install it with: pip install rembg onnxruntime",
        ) from exc

    with _rembg_lock:
        if model_name not in _rembg_sessions:
            try:
                _rembg_sessions[model_name] = new_session(model_name)
            except Exception as exc:
                raise HTTPException(
                    status_code=503,
                    detail=(
                        f"Failed to load rembg model '{model_name}': {exc}. "
                        "Ensure the server has network access for first-time model download or pre-download the ONNX model."
                    ),
                ) from exc
        return _rembg_sessions[model_name]


def _estimate_bg_color_lab(
    bgr: np.ndarray, alpha: Optional[np.ndarray] = None
) -> Tuple[np.ndarray, float, np.ndarray]:
    """Estimate the dominant background color in LAB and BGR from transparent or border pixels."""
    h, w = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    strip = max(2, min(10, int(min(h, w) * 0.04)))

    border_mask = np.zeros((h, w), dtype=bool)
    border_mask[:strip, :] = True
    border_mask[-strip:, :] = True
    border_mask[:, :strip] = True
    border_mask[:, -strip:] = True

    sample_mask = border_mask
    if alpha is not None:
        trans_border = border_mask & (alpha < 25)
        if np.count_nonzero(trans_border) >= 20:
            sample_mask = trans_border
        elif np.count_nonzero(alpha < 25) >= 100:
            sample_mask = alpha < 25

    samples_lab = lab[sample_mask].astype(np.float32)
    samples_bgr = bgr[sample_mask].astype(np.float32)
    median_lab = np.median(samples_lab, axis=0)
    median_bgr = np.median(samples_bgr, axis=0)
    diffs = np.linalg.norm(samples_lab - median_lab, axis=1)
    std_dist = float(np.std(diffs))
    return median_lab, std_dist, median_bgr


def _is_stamp_or_logo_like(bgr: np.ndarray) -> bool:
    """Conservatively detect stamps, circular seals, signatures, and logos on uniform paper/solid backgrounds."""
    h, w = bgr.shape[:2]
    median_lab, std_dist, _ = _estimate_bg_color_lab(bgr)
    if std_dist > 22.0:
        return False

    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    dist = np.linalg.norm(lab - median_lab, axis=2)
    bg_ratio = float(np.mean(dist < 28.0))
    lightness = float(median_lab[0])  # OpenCV LAB L is [0..255]

    # Uniform light paper or very uniform solid backdrop with distinct graphic foreground
    if (lightness > 175.0 and std_dist < 18.0 and 0.35 <= bg_ratio <= 0.995):
        return True
    if std_dist < 10.0 and 0.45 <= bg_ratio <= 0.995:
        return True
    return False


def _remove_outer_uniform_bg(
    bgr: np.ndarray,
    tolerance: int = 34,
    edge_smooth: int = 1,
) -> np.ndarray:
    """Remove only border-connected background via LAB floodFill while keeping enclosed interiors intact.

    Produces a smooth anti-aliased alpha channel that preserves thin stamp/signature ink strokes.
    """
    h, w = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    median_lab, _, _ = _estimate_bg_color_lab(bgr)
    lab_f = lab.astype(np.float32)

    # Flood-fill mask is (h+2, w+2)
    ff_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
    dist_to_bg = np.linalg.norm(lab_f - median_lab, axis=2)

    # Tolerance scaling: UI/param 0..100 maps smoothly to LAB distance
    tol_dist = float(np.clip(tolerance, 5, 100)) * 0.72 + 8.0
    lo_up = (
        int(np.clip(tol_dist * 0.85, 4, 80)),
        int(np.clip(tol_dist * 0.65, 4, 65)),
        int(np.clip(tol_dist * 0.65, 4, 65)),
    )
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)

    # Collect border seed coordinates matching the background
    seeds: List[Tuple[int, int]] = []
    step = max(1, min(h, w) // 64)
    for x in range(0, w, step):
        if dist_to_bg[0, x] <= tol_dist:
            seeds.append((x, 0))
        if dist_to_bg[h - 1, x] <= tol_dist:
            seeds.append((x, h - 1))
    for y in range(0, h, step):
        if dist_to_bg[y, 0] <= tol_dist:
            seeds.append((0, y))
        if dist_to_bg[y, w - 1] <= tol_dist:
            seeds.append((w - 1, y))

    for sx, sy in seeds:
        if ff_mask[sy + 1, sx + 1] == 0:
            cv2.floodFill(lab, ff_mask, (sx, sy), 0, lo_up, lo_up, flags)

    outer_bg = ff_mask[1:-1, 1:-1] > 0

    # Base alpha: 0 on border-connected background, 255 everywhere else (including enclosed holes!)
    alpha = np.where(outer_bg, 0, 255).astype(np.uint8)

    # Soft anti-aliased transition band around the outer boundary to eliminate white halos on thin ink
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_edge = cv2.dilate(outer_bg.astype(np.uint8), kernel, iterations=2) & (~outer_bg).astype(np.uint8)
    if np.any(fg_edge):
        edge_dist = dist_to_bg[fg_edge > 0]
        low_t = tol_dist * 0.72
        high_t = tol_dist * 1.45
        soft = np.clip((edge_dist - low_t) / max(1.0, high_t - low_t), 0.0, 1.0)
        # Keep strongly colored / dark pixels crisp at full opacity
        alpha[fg_edge > 0] = np.minimum(alpha[fg_edge > 0], (soft * 255.0).astype(np.uint8))

    if edge_smooth > 0:
        alpha = _smooth_alpha_boundary(alpha, strength=edge_smooth)

    return alpha


def _smooth_alpha_boundary(alpha: np.ndarray, strength: int = 1) -> np.ndarray:
    """Apply subtle Gaussian smoothing strictly along the alpha boundary band."""
    strength = int(np.clip(strength, 0, 4))
    if strength == 0:
        return alpha
    ksize = strength * 2 + 1
    blurred = cv2.GaussianBlur(alpha, (ksize, ksize), 0)
    # Identify boundary pixels where alpha transitions
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_bin = (alpha > 15).astype(np.uint8)
    band = (cv2.dilate(fg_bin, kernel, iterations=1) - cv2.erode(fg_bin, kernel, iterations=1)) > 0
    out = alpha.copy()
    out[band] = blurred[band]
    return out


def _clean_alpha_speckles(alpha: np.ndarray) -> np.ndarray:
    """Remove tiny semi-transparent dust speckles in empty exterior without hurting thin strokes."""
    out = alpha.copy()
    out[out < 8] = 0
    out[out > 247] = 255
    return out


def _count_interior_candidates(
    current_rgba: np.ndarray,
    orig_bgr: Optional[np.ndarray] = None,
    tolerance: int = 36,
    min_area: int = 80,
) -> int:
    try:
        res = _find_interior_regions_internal(
            current_rgba, orig_bgr=orig_bgr, tolerance=tolerance, min_area=min_area, max_regions=40
        )
        return len(res["regions"])
    except Exception:
        return 0


def _find_interior_regions_internal(
    current_rgba: np.ndarray,
    orig_bgr: Optional[np.ndarray] = None,
    tolerance: int = 36,
    min_area: int = 80,
    max_regions: int = 40,
) -> dict:
    """Detect enclosed opaque regions resembling background (e.g. seal centers, letter counters, logo loops)."""
    h, w = current_rgba.shape[:2]
    total_pixels = h * w
    cur_bgr = cv2.cvtColor(current_rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    alpha = current_rgba[:, :, 3]
    ref_bgr = orig_bgr if orig_bgr is not None and orig_bgr.shape[:2] == (h, w) else cur_bgr

    median_lab, _, _ = _estimate_bg_color_lab(ref_bgr, alpha=alpha)
    cur_lab = cv2.cvtColor(cur_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)

    # Distance from each pixel to the estimated outer background color
    dist_to_bg = np.linalg.norm(cur_lab - median_lab, axis=2)

    # Scale tolerance [5..100] to perceptual LAB distance threshold
    tol_dist = float(np.clip(tolerance, 5, 100)) * 0.85 + 10.0

    opaque_mask = alpha > 40
    # Candidate pixels: opaque AND similar in color to the outer background
    candidate_mask = (opaque_mask & (dist_to_bg <= tol_dist)).astype(np.uint8)

    # Use 4-connectivity so thin diagonal rims on circular seals keep interior strictly separated
    num_labels, labels, stats, _ = cv2.connectedComponentsWithStats(candidate_mask, connectivity=4)

    # Adaptive minimum area so tiny speckles don't overwhelm the UI on large images
    effective_min_area = max(int(min_area), int(total_pixels * 0.00015))
    dil_kernel = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3))

    regions = []
    for label_id in range(1, num_labels):
        area = int(stats[label_id, cv2.CC_STAT_AREA])
        if area < effective_min_area:
            continue
        # Ignore massive region covering nearly the whole image
        if area > int(total_pixels * 0.82):
            continue

        x = int(stats[label_id, cv2.CC_STAT_LEFT])
        y = int(stats[label_id, cv2.CC_STAT_TOP])
        bw = int(stats[label_id, cv2.CC_STAT_WIDTH])
        bh = int(stats[label_id, cv2.CC_STAT_HEIGHT])

        # Strictly skip components touching the outer image frame
        if x == 0 or y == 0 or (x + bw) >= w or (y + bh) >= h:
            continue

        # Work inside padded ROI for fast enclosure & distance transform computation
        pad = 2
        x0, y0 = max(0, x - pad), max(0, y - pad)
        x1, y1 = min(w, x + bw + pad), min(h, y + bh + pad)
        comp_roi = (labels[y0:y1, x0:x1] == label_id).astype(np.uint8)
        alpha_roi = alpha[y0:y1, x0:x1]

        # Measure how strongly this component is enclosed by opaque foreground pixels
        ring_roi = (cv2.dilate(comp_roi, dil_kernel, iterations=1) - comp_roi) > 0
        ring_count = int(np.count_nonzero(ring_roi))
        if ring_count == 0:
            continue
        opaque_neighbors = int(np.count_nonzero(ring_roi & (alpha_roi > 40)))
        enclosure_ratio = opaque_neighbors / ring_count

        # Keep enclosed interior holes (require >= 65% opaque enclosure so open exterior background isn't listed)
        if enclosure_ratio < 0.65:
            continue

        # Use distance transform to pick a guaranteed deepest interior seed pixel
        dist_tf = cv2.distanceTransform(comp_roi, cv2.DIST_L2, 5)
        _, _, _, max_loc = cv2.minMaxLoc(dist_tf)
        seed_x = int(x0 + max_loc[0])
        seed_y = int(y0 + max_loc[1])

        rgb_pixels = current_rgba[y0:y1, x0:x1, :3][comp_roi > 0]
        mean_rgb = np.mean(rgb_pixels, axis=0)
        mean_hex = "#{:02x}{:02x}{:02x}".format(
            int(round(mean_rgb[0])), int(round(mean_rgb[1])), int(round(mean_rgb[2]))
        )

        region_dists = dist_to_bg[y0:y1, x0:x1][comp_roi > 0]
        mean_dist = float(np.mean(region_dists))
        match_score = round(float(np.clip((1.0 - mean_dist / max(tol_dist * 1.4, 1.0)) * 100.0, 0.0, 100.0)), 1)

        regions.append(
            {
                "seed_x": seed_x,
                "seed_y": seed_y,
                "bbox": {"x": x, "y": y, "width": bw, "height": bh},
                "area": area,
                "area_percent": round((area / total_pixels) * 100.0, 2),
                "mean_color": mean_hex,
                "enclosure_ratio": round(enclosure_ratio * 100.0, 1),
                "color_match_score": match_score,
            }
        )

    regions.sort(key=lambda r: r["area"], reverse=True)
    regions = regions[:max_regions]
    for idx, r in enumerate(regions, start=1):
        r["id"] = idx

    border_bgr_med = _estimate_bg_color_lab(ref_bgr, alpha=alpha)[2]
    bg_hex = "#{:02x}{:02x}{:02x}".format(
        int(np.clip(round(float(border_bgr_med[2])), 0, 255)),
        int(np.clip(round(float(border_bgr_med[1])), 0, 255)),
        int(np.clip(round(float(border_bgr_med[0])), 0, 255)),
    )

    return {
        "width": w,
        "height": h,
        "detected_bg_color": bg_hex,
        "tolerance": tolerance,
        "count": len(regions),
        "regions": regions,
    }


def _run_rembg_alpha(
    orig_img: Image.Image,
    selected_model: str,
    alpha_matting: bool = False,
) -> np.ndarray:
    try:
        from rembg import remove
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail="rembg is not installed on the server. Install it with: pip install rembg onnxruntime",
        ) from exc

    orig_w, orig_h = orig_img.size
    session = _get_rembg_session(selected_model)
    try:
        result = remove(
            orig_img,
            session=session,
            alpha_matting=alpha_matting,
            alpha_matting_foreground_threshold=240,
            alpha_matting_background_threshold=15,
            alpha_matting_erode_size=4,
            post_process_mask=True,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Background removal failed: {exc}"
        ) from exc

    if isinstance(result, bytes):
        import io
        ai_img = Image.open(io.BytesIO(result)).convert("RGBA")
    else:
        ai_img = result.convert("RGBA")

    if ai_img.size != (orig_w, orig_h):
        ai_img = ai_img.resize((orig_w, orig_h), Image.Resampling.LANCZOS)
    return np.array(ai_img)[:, :, 3]


def remove_background(
    image_path: Path,
    bg_color: Optional[str] = None,
    alpha_matting: bool = False,
    model_name: Optional[str] = None,
    content_type: str = "auto",
    edge_smooth: int = 1,
    tolerance: int = 34,
    remove_interior: Optional[bool] = None,
    decontaminate: bool = True,
    target_color: Optional[str] = None,
    contiguous: bool = False,
    despeckle: int = 0,
    use_grabcut: bool = True,
) -> Tuple[Path, str, dict]:
    settings = get_settings()
    selected_model = model_name or settings.rembg_model
    allowed_models = {"u2net", "u2netp", "isnet-general-use", "u2net_human_seg"}
    if selected_model not in allowed_models:
        selected_model = settings.rembg_model

    orig_img = _open_image(image_path).convert("RGBA")
    orig_w, orig_h = orig_img.size
    orig_rgba_np = np.array(orig_img)
    orig_rgb = orig_rgba_np[:, :, :3]
    orig_bgr = cv2.cvtColor(orig_rgb, cv2.COLOR_RGB2BGR)

    mode_req = (content_type or "auto").strip().lower()
    if mode_req == "general":
        mode_req = "standard"
    elif mode_req not in ("auto", "standard", "stamp", "logo_signature", "color_remove", "precision"):
        mode_req = "auto"

    if mode_req == "color_remove" and target_color:
        target_rgb = np.array(_hex_to_rgb(target_color), dtype=np.uint8)
        out_rgba_np, engine_mode = bg_removal_engine.remove_color_precision(
            rgb=orig_rgb,
            target_bg_rgb=target_rgb,
            tolerance=tolerance,
            edge_smooth=edge_smooth,
            contiguous=contiguous,
            decontaminate=decontaminate,
        )
    elif mode_req == "logo_signature":
        do_interior = True if remove_interior is None else bool(remove_interior)
        out_rgba_np, engine_mode = bg_removal_engine.remove_logo_signature_precision(
            rgb=orig_rgb,
            tolerance=tolerance,
            edge_smooth=edge_smooth,
            remove_interior=do_interior,
            decontaminate=decontaminate,
            despeckle=despeckle,
            use_local_bg=True,
        )
    elif mode_req == "stamp":
        # Preserve backwards-compat behavior: remove outer background cleanly unless caller opts into interior
        do_interior = False if remove_interior is None else bool(remove_interior)
        out_rgba_np, engine_mode = bg_removal_engine.remove_logo_signature_precision(
            rgb=orig_rgb,
            tolerance=tolerance,
            edge_smooth=edge_smooth,
            remove_interior=do_interior,
            decontaminate=decontaminate,
            despeckle=despeckle,
            use_local_bg=True,
        )
        engine_mode = "hybrid-stamp-preserve" if not do_interior else "hybrid-stamp-full"
    elif mode_req == "precision":
        do_interior = True if remove_interior is None else bool(remove_interior)
        ai_alpha = _run_rembg_alpha(orig_img, selected_model, alpha_matting=alpha_matting)
        out_rgba_np, engine_mode = bg_removal_engine.remove_advanced_precision_hybrid(
            rgb=orig_rgb,
            ai_alpha=ai_alpha,
            tolerance=tolerance,
            edge_smooth=edge_smooth,
            remove_interior=do_interior,
            decontaminate=decontaminate,
            use_grabcut=use_grabcut,
        )
    elif mode_req == "auto" and bg_removal_engine.is_logo_or_signature_like(orig_bgr):
        do_interior = False if remove_interior is None else bool(remove_interior)
        out_rgba_np, _ = bg_removal_engine.remove_logo_signature_precision(
            rgb=orig_rgb,
            tolerance=tolerance,
            edge_smooth=edge_smooth,
            remove_interior=do_interior,
            decontaminate=decontaminate,
            despeckle=despeckle,
            use_local_bg=True,
        )
        engine_mode = "auto-stamp-preserve" if not do_interior else "auto-logo-precision"
    else:
        # Standard AI Background Removal (rembg + edge-preserving alpha + color decontamination)
        ai_alpha = _run_rembg_alpha(orig_img, selected_model, alpha_matting=alpha_matting)
        if edge_smooth > 0:
            ai_alpha = bg_removal_engine.smooth_alpha_boundary(ai_alpha, strength=edge_smooth)
        ai_alpha = _clean_alpha_speckles(ai_alpha)
        out_rgb = orig_rgb.copy()
        if decontaminate:
            _, _, bg_bgr_med = bg_removal_engine.estimate_bg_color_lab(orig_bgr, alpha=ai_alpha)
            bg_rgb_med = np.clip(np.round(bg_bgr_med[::-1]), 0, 255).astype(np.uint8)
            out_rgb = bg_removal_engine.decontaminate_edges(out_rgb, ai_alpha, bg_rgb_med, strength=0.75)
        out_rgba_np = np.dstack([out_rgb, ai_alpha])
        engine_mode = f"rembg ({selected_model})"

    out_img = Image.fromarray(out_rgba_np, mode="RGBA")
    # Count enclosed interior candidates WITHOUT removing them automatically
    interior_count = _count_interior_candidates(out_rgba_np, orig_bgr=orig_bgr, tolerance=max(28, tolerance))
    transparent_pct = round(float(np.mean(out_rgba_np[:, :, 3] < 16)) * 100.0, 1)

    if bg_color and bg_color.lower() != "transparent":
        rgb = _hex_to_rgb(bg_color)
        composite = Image.new("RGBA", out_img.size, (*rgb, 255))
        composite.alpha_composite(out_img)
        out_img = composite

    out_path = make_temp_path(suffix=".png")
    out_img.save(out_path, format="PNG", optimize=True)
    meta = {
        "width": out_img.width,
        "height": out_img.height,
        "original_width": orig_w,
        "original_height": orig_h,
        "model": selected_model,
        "engine_mode": engine_mode,
        "interior_regions": interior_count,
        "alpha_coverage": transparent_pct,
    }
    return out_path, "image/png", meta


def detect_interior_regions(
    current_path: Path,
    original_path: Optional[Path] = None,
    tolerance: int = 36,
    min_area: int = 80,
    max_regions: int = 40,
) -> dict:
    """Detect enclosed interior background-like regions inside the current RGBA image."""
    current_img = _open_image(current_path).convert("RGBA")
    current_rgba = np.array(current_img)
    orig_bgr = None
    if original_path is not None and original_path.exists():
        orig_img = _open_image(original_path).convert("RGB")
        if orig_img.size != current_img.size:
            orig_img = orig_img.resize(current_img.size, Image.Resampling.LANCZOS)
        orig_bgr = cv2.cvtColor(np.array(orig_img), cv2.COLOR_RGB2BGR)

    return _find_interior_regions_internal(
        current_rgba=current_rgba,
        orig_bgr=orig_bgr,
        tolerance=tolerance,
        min_area=min_area,
        max_regions=max_regions,
    )


def magic_erase_regions(
    current_path: Path,
    regions: List[dict],
    original_path: Optional[Path] = None,
    default_tolerance: int = 28,
    edge_feather: int = 1,
    bg_color: Optional[str] = None,
) -> Tuple[Path, str, dict]:
    """Erase (or restore) user-selected connected regions using OpenCV LAB floodFill."""
    if not regions:
        raise HTTPException(status_code=400, detail="Select at least one region to erase.")

    current_img = _open_image(current_path).convert("RGBA")
    rgba = np.array(current_img).copy()
    h, w = rgba.shape[:2]

    orig_rgba = None
    if original_path is not None and original_path.exists():
        orig_img = _open_image(original_path).convert("RGBA")
        if orig_img.size != (w, h):
            orig_img = orig_img.resize((w, h), Image.Resampling.LANCZOS)
        orig_rgba = np.array(orig_img)

    cur_bgr = cv2.cvtColor(rgba[:, :, :3], cv2.COLOR_RGB2BGR)
    cur_lab = cv2.cvtColor(cur_bgr, cv2.COLOR_BGR2LAB)
    orig_lab = (
        cv2.cvtColor(cv2.cvtColor(orig_rgba[:, :, :3], cv2.COLOR_RGB2BGR), cv2.COLOR_BGR2LAB)
        if orig_rgba is not None
        else cur_lab
    )

    total_erase_mask = np.zeros((h, w), dtype=np.uint8)
    total_restore_mask = np.zeros((h, w), dtype=np.uint8)
    valid_clicks = 0
    edge_feather = int(np.clip(edge_feather, 0, 5))

    for item in regions:
        if not isinstance(item, dict):
            continue
        try:
            sx = int(round(float(item.get("x"))))
            sy = int(round(float(item.get("y"))))
        except (TypeError, ValueError):
            continue

        if sx < 0 or sx >= w or sy < 0 or sy >= h:
            continue

        mode = str(item.get("mode", "erase")).lower()
        tol = int(np.clip(int(item.get("tolerance", default_tolerance)), 1, 100))
        contiguous = bool(item.get("contiguous", True))

        # Scale user tolerance [1..100] to OpenCV LAB color range
        tol_l = int(np.clip(round(tol * 0.78 + 3), 2, 85))
        tol_ab = int(np.clip(round(tol * 0.60 + 2), 2, 65))
        lo_up = (tol_l, tol_ab, tol_ab)

        valid_clicks += 1

        if mode == "restore" and orig_rgba is not None:
            seed_lab = orig_lab[sy, sx].astype(np.float32)
            if contiguous:
                ff_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
                flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
                cv2.floodFill(orig_lab.copy(), ff_mask, (sx, sy), 0, lo_up, lo_up, flags)
                matched = ff_mask[1:-1, 1:-1] > 0
            else:
                diff = np.linalg.norm(orig_lab.astype(np.float32) - seed_lab, axis=2)
                matched = diff <= float(tol) * 0.85 + 4.0
            total_restore_mask[matched] = 255
        else:
            # Skip clicking on an already completely transparent pixel unless contiguous=False
            if rgba[sy, sx, 3] <= 5 and contiguous:
                continue
            seed_lab = cur_lab[sy, sx].astype(np.float32)
            if contiguous:
                # Barrier: existing transparent pixels prevent flood fill from leaking into unrelated parts
                ff_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
                ff_mask[1:-1, 1:-1][rgba[:, :, 3] <= 5] = 1
                ff_mask[sy + 1, sx + 1] = 0
                flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
                cv2.floodFill(cur_lab.copy(), ff_mask, (sx, sy), 0, lo_up, lo_up, flags)
                matched = ff_mask[1:-1, 1:-1] == 255
            else:
                diff = np.linalg.norm(cur_lab.astype(np.float32) - seed_lab, axis=2)
                matched = (rgba[:, :, 3] > 5) & (diff <= float(tol) * 0.85 + 4.0)
            total_erase_mask[matched] = 255

    if valid_clicks == 0:
        raise HTTPException(
            status_code=400,
            detail=f"All clicked coordinates are outside image bounds ({w}x{h}).",
        )

    pixels_removed = 0
    if np.any(total_erase_mask):
        mask_bool = total_erase_mask > 0
        before_opaque = int(np.count_nonzero(rgba[:, :, 3] > 15))
        # Estimate removed region's mean RGB for edge color decontamination (kills white/grey halos)
        erased_bg_rgb = np.median(rgba[:, :, :3][mask_bool], axis=0).astype(np.uint8)
        if edge_feather > 0:
            # Smooth ONLY the outer rim of the erased region so foreground strokes remain untouched
            k = edge_feather * 2 + 1
            soft_erase = cv2.GaussianBlur(total_erase_mask.astype(np.float32) / 255.0, (k, k), 0)
            # Inside the core erased area force full transparency (alpha = 0)
            soft_erase[mask_bool] = 1.0
            # Never touch pixels outside the feathered border
            keep_factor = 1.0 - soft_erase
            new_alpha = np.round(rgba[:, :, 3].astype(np.float32) * keep_factor).astype(np.uint8)
            new_alpha[mask_bool] = 0
            rgba[:, :, 3] = new_alpha
            # Unmix residual background color from the feathered boundary band
            rgba[:, :, :3] = bg_removal_engine.decontaminate_edges(
                rgba[:, :, :3], rgba[:, :, 3], erased_bg_rgb, strength=0.75
            )
        else:
            rgba[mask_bool, 3] = 0
        after_opaque = int(np.count_nonzero(rgba[:, :, 3] > 15))
        pixels_removed = max(0, before_opaque - after_opaque)

    if orig_rgba is not None and np.any(total_restore_mask):
        rmask = total_restore_mask > 0
        rgba[rmask] = orig_rgba[rmask]

    out_img = Image.fromarray(rgba, mode="RGBA")
    transparent_pct = round(float(np.mean(rgba[:, :, 3] < 16)) * 100.0, 1)

    if bg_color and bg_color.lower() != "transparent":
        rgb = _hex_to_rgb(bg_color)
        composite = Image.new("RGBA", out_img.size, (*rgb, 255))
        composite.alpha_composite(out_img)
        out_img = composite

    out_path = make_temp_path(suffix=".png")
    out_img.save(out_path, format="PNG", optimize=True)
    return out_path, "image/png", {
        "width": w,
        "height": h,
        "regions_applied": valid_clicks,
        "pixels_removed": pixels_removed,
        "alpha_coverage": transparent_pct,
    }


def compress_image(
    image_path: Path,
    quality: int = 75,
    output_format: Optional[str] = None,
    max_width: Optional[int] = None,
    max_height: Optional[int] = None,
) -> Tuple[Path, str, dict]:
    quality = max(1, min(100, int(quality)))
    img = _open_image(image_path)
    original_bytes = image_path.stat().st_size
    orig_w, orig_h = img.size

    if max_width or max_height:
        tw = max_width or orig_w
        th = max_height or orig_h
        img.thumbnail((tw, th), Image.Resampling.LANCZOS)

    orig_ext = image_path.suffix.lower().lstrip(".")
    fmt_key = (output_format or orig_ext or "jpeg").lower()
    if fmt_key not in FORMAT_TO_PILLOW:
        fmt_key = "jpeg"

    pil_fmt = FORMAT_TO_PILLOW[fmt_key]
    ext = FORMAT_TO_EXT[fmt_key]
    mime = FORMAT_TO_MIME[fmt_key]
    out_path = make_temp_path(suffix=ext)

    if pil_fmt == "JPEG":
        save_img = _flatten_alpha(img)
        save_img.save(
            out_path,
            format="JPEG",
            quality=quality,
            optimize=True,
            progressive=True,
        )
    elif pil_fmt == "WEBP":
        save_img = img if img.mode in ("RGB", "RGBA") else img.convert("RGBA")
        save_img.save(out_path, format="WEBP", quality=quality, method=6)
    elif pil_fmt == "PNG":
        # Combine lossless zlib compression + optional palette quantization for meaningful savings
        if quality < 90:
            colors = max(16, min(256, int(16 + (quality / 90) * 240)))
            save_img = img.convert("RGBA").quantize(colors=colors, method=Image.Quantize.FASTOCTREE)
        else:
            save_img = img
        save_img.save(out_path, format="PNG", optimize=True, compress_level=9)
    else:
        img.save(out_path, format=pil_fmt)

    new_bytes = out_path.stat().st_size
    saved_pct = round((1 - new_bytes / original_bytes) * 100, 1) if original_bytes > 0 else 0.0
    meta = {
        "original_size": original_bytes,
        "compressed_size": new_bytes,
        "saved_percent": saved_pct,
        "width": img.width,
        "height": img.height,
        "format": pil_fmt,
        "extension": ext,
    }
    return out_path, mime, meta


def convert_image(
    image_path: Path,
    target_format: str,
    quality: int = 92,
    bg_color: str = "#FFFFFF",
) -> Tuple[Path, str, dict]:
    fmt_key = target_format.lower().strip().lstrip(".")
    if fmt_key not in FORMAT_TO_PILLOW:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported target format '{target_format}'. Use JPG, PNG, or WEBP.",
        )
    quality = max(1, min(100, int(quality)))
    img = _open_image(image_path)
    pil_fmt = FORMAT_TO_PILLOW[fmt_key]
    ext = FORMAT_TO_EXT[fmt_key]
    mime = FORMAT_TO_MIME[fmt_key]
    out_path = make_temp_path(suffix=ext)

    if pil_fmt == "JPEG":
        rgb = _flatten_alpha(img, _hex_to_rgb(bg_color))
        rgb.save(out_path, format="JPEG", quality=quality, optimize=True)
    elif pil_fmt == "BMP":
        rgb = _flatten_alpha(img, _hex_to_rgb(bg_color))
        rgb.save(out_path, format="BMP")
    elif pil_fmt == "WEBP":
        save_img = img if img.mode in ("RGB", "RGBA") else img.convert("RGBA")
        save_img.save(out_path, format="WEBP", quality=quality, method=6)
    elif pil_fmt == "PNG":
        save_img = img if img.mode in ("RGB", "RGBA", "L", "LA") else img.convert("RGBA")
        save_img.save(out_path, format="PNG", optimize=True)
    else:
        img.save(out_path, format=pil_fmt)

    return out_path, mime, {
        "width": img.width,
        "height": img.height,
        "format": pil_fmt,
        "extension": ext,
        "size": out_path.stat().st_size,
    }


def resize_image(
    image_path: Path,
    width: Optional[int] = None,
    height: Optional[int] = None,
    percentage: Optional[float] = None,
    maintain_aspect: bool = True,
    quality: int = 92,
) -> Tuple[Path, str, dict]:
    img = _open_image(image_path)
    orig_w, orig_h = img.size

    if percentage is not None and percentage > 0:
        if percentage > 1000:
            raise HTTPException(status_code=400, detail="Percentage cannot exceed 1000%.")
        new_w = max(1, int(round(orig_w * (percentage / 100.0))))
        new_h = max(1, int(round(orig_h * (percentage / 100.0))))
    elif width or height:
        if maintain_aspect:
            if width and not height:
                ratio = width / orig_w
                new_w, new_h = width, max(1, int(round(orig_h * ratio)))
            elif height and not width:
                ratio = height / orig_h
                new_w, new_h = max(1, int(round(orig_w * ratio))), height
            else:
                ratio = min(width / orig_w, height / orig_h)
                new_w = max(1, int(round(orig_w * ratio)))
                new_h = max(1, int(round(orig_h * ratio)))
        else:
            new_w = width or orig_w
            new_h = height or orig_h
    else:
        raise HTTPException(status_code=400, detail="Provide width, height, or percentage.")

    if new_w < 1 or new_h < 1 or new_w > 16000 or new_h > 16000:
        raise HTTPException(
            status_code=400, detail="Target dimensions must be between 1 and 16000 pixels."
        )

    # Use OpenCV high quality interpolation for crisp results
    arr = np.array(img.convert("RGBA" if "A" in img.mode else "RGB"))
    interp = cv2.INTER_AREA if (new_w < orig_w and new_h < orig_h) else cv2.INTER_CUBIC
    resized_arr = cv2.resize(arr, (new_w, new_h), interpolation=interp)
    resized = Image.fromarray(resized_arr)

    ext = image_path.suffix.lower()
    fmt_key = ext.lstrip(".")
    if fmt_key not in ("jpg", "jpeg", "png", "webp"):
        fmt_key = "png"
        ext = ".png"
    pil_fmt = FORMAT_TO_PILLOW[fmt_key]
    mime = FORMAT_TO_MIME[fmt_key]
    out_path = make_temp_path(suffix=ext)

    if pil_fmt == "JPEG":
        _flatten_alpha(resized).save(out_path, format="JPEG", quality=max(1, min(100, quality)), optimize=True)
    elif pil_fmt == "WEBP":
        resized.save(out_path, format="WEBP", quality=max(1, min(100, quality)))
    else:
        resized.save(out_path, format="PNG", optimize=True)

    return out_path, mime, {
        "original_width": orig_w,
        "original_height": orig_h,
        "width": new_w,
        "height": new_h,
        "extension": ext,
    }


def crop_image(
    image_path: Path,
    x: int,
    y: int,
    width: int,
    height: int,
) -> Tuple[Path, str, dict]:
    img = _open_image(image_path)
    img_w, img_h = img.size

    if width <= 0 or height <= 0:
        raise HTTPException(status_code=400, detail="Crop width and height must be positive.")

    left = max(0, min(x, img_w - 1))
    top = max(0, min(y, img_h - 1))
    right = max(left + 1, min(x + width, img_w))
    bottom = max(top + 1, min(y + height, img_h))

    cropped = img.crop((left, top, right, bottom))

    ext = image_path.suffix.lower()
    fmt_key = ext.lstrip(".")
    if fmt_key not in ("jpg", "jpeg", "png", "webp"):
        fmt_key = "png"
        ext = ".png"
    pil_fmt = FORMAT_TO_PILLOW[fmt_key]
    mime = FORMAT_TO_MIME[fmt_key]
    out_path = make_temp_path(suffix=ext)

    if pil_fmt == "JPEG":
        _flatten_alpha(cropped).save(out_path, format="JPEG", quality=95, optimize=True)
    elif pil_fmt == "WEBP":
        cropped.save(out_path, format="WEBP", quality=95)
    else:
        cropped.save(out_path, format="PNG", optimize=True)

    return out_path, mime, {
        "width": cropped.width,
        "height": cropped.height,
        "crop_box": [left, top, right, bottom],
        "extension": ext,
    }


def rotate_image(
    image_path: Path,
    angle: float = 0.0,
    flip_horizontal: bool = False,
    flip_vertical: bool = False,
    expand: bool = True,
    bg_color: str = "#FFFFFF",
) -> Tuple[Path, str, dict]:
    img = _open_image(image_path)

    if flip_horizontal:
        img = ImageOps.mirror(img)
    if flip_vertical:
        img = ImageOps.flip(img)

    normalized_angle = angle % 360
    if normalized_angle != 0:
        # Pillow rotates counter-clockwise; negate for intuitive clockwise UI rotation
        if normalized_angle == 90:
            img = img.transpose(Image.Transpose.ROTATE_270)
        elif normalized_angle == 180:
            img = img.transpose(Image.Transpose.ROTATE_180)
        elif normalized_angle == 270:
            img = img.transpose(Image.Transpose.ROTATE_90)
        else:
            has_alpha = img.mode in ("RGBA", "LA")
            fill = (0, 0, 0, 0) if has_alpha else _hex_to_rgb(bg_color)
            if has_alpha:
                img = img.convert("RGBA")
            img = img.rotate(
                -normalized_angle,
                resample=Image.Resampling.BICUBIC,
                expand=expand,
                fillcolor=fill,
            )

    ext = image_path.suffix.lower()
    fmt_key = ext.lstrip(".")
    if fmt_key not in ("jpg", "jpeg", "png", "webp"):
        fmt_key = "png"
        ext = ".png"
    pil_fmt = FORMAT_TO_PILLOW[fmt_key]
    mime = FORMAT_TO_MIME[fmt_key]
    out_path = make_temp_path(suffix=ext)

    if pil_fmt == "JPEG":
        _flatten_alpha(img, _hex_to_rgb(bg_color)).save(out_path, format="JPEG", quality=95, optimize=True)
    elif pil_fmt == "WEBP":
        img.save(out_path, format="WEBP", quality=95)
    else:
        img.save(out_path, format="PNG", optimize=True)

    return out_path, mime, {
        "width": img.width,
        "height": img.height,
        "angle": normalized_angle,
        "extension": ext,
    }


def images_to_pdf(
    image_paths: List[Path],
    page_size: str = "a4",
    orientation: str = "portrait",
    margin_mm: float = 10.0,
) -> Tuple[Path, str, dict]:
    if not image_paths:
        raise HTTPException(status_code=400, detail="Please upload at least one image.")

    import fitz  # PyMuPDF

    sizes = {
        "a4": (595.28, 841.89),
        "letter": (612.0, 792.0),
        "legal": (612.0, 1008.0),
    }
    margin_pt = max(0.0, min(50.0, margin_mm)) * 2.83465
    doc = fitz.open()

    try:
        for path in image_paths:
            img = _open_image(path)
            rgb = _flatten_alpha(img)
            tmp_img = make_temp_path(suffix=".jpg")
            try:
                rgb.save(tmp_img, format="JPEG", quality=92)
                iw, ih = rgb.size
                if page_size.lower() == "fit":
                    pw, ph = float(iw), float(ih)
                    page = doc.new_page(width=pw, height=ph)
                    rect = fitz.Rect(0, 0, pw, ph)
                else:
                    pw, ph = sizes.get(page_size.lower(), sizes["a4"])
                    if orientation.lower() == "landscape" or (
                        orientation.lower() == "auto" and iw > ih
                    ):
                        pw, ph = max(pw, ph), min(pw, ph)
                    else:
                        pw, ph = min(pw, ph), max(pw, ph)
                    page = doc.new_page(width=pw, height=ph)
                    avail_w = max(1.0, pw - 2 * margin_pt)
                    avail_h = max(1.0, ph - 2 * margin_pt)
                    scale = min(avail_w / iw, avail_h / ih)
                    dw, dh = iw * scale, ih * scale
                    x0 = (pw - dw) / 2
                    y0 = (ph - dh) / 2
                    rect = fitz.Rect(x0, y0, x0 + dw, y0 + dh)

                page.insert_image(rect, filename=str(tmp_img))
            finally:
                tmp_img.unlink(missing_ok=True)

        out_path = make_temp_path(suffix=".pdf")
        doc.save(str(out_path), deflate=True, garbage=3)
        page_count = len(doc)
    finally:
        doc.close()

    return out_path, "application/pdf", {
        "page_count": page_count,
        "page_size": page_size,
    }
