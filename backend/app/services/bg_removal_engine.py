"""Advanced hybrid background removal, alpha matting, and color decontamination engine.

Optimized for company logos, circular seals, rubber stamps, handwritten signatures
(purple, blue, red, black ink), text-based logos, multi-color logos, and scanned documents,
while preserving standard rembg AI segmentation for general photographs.
"""

from typing import List, Optional, Tuple
import cv2
import numpy as np


def estimate_bg_color_lab(
    bgr: np.ndarray, alpha: Optional[np.ndarray] = None
) -> Tuple[np.ndarray, float, np.ndarray]:
    """Estimate dominant background color in LAB and BGR from transparent or border pixels."""
    h, w = bgr.shape[:2]
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
    strip = max(2, min(12, int(min(h, w) * 0.04)))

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


def estimate_local_background_bgr(
    bgr: np.ndarray, global_bg_bgr: np.ndarray, is_light_bg: bool
) -> np.ndarray:
    """Estimate smoothly varying local paper/backdrop color (handles uneven scan lighting/shadows).

    Uses a downscaled morphological envelope so ink strokes are suppressed without blurring borders
    or running slow full-res kernels on large images.
    """
    h, w = bgr.shape[:2]
    max_side = max(h, w)
    scale = min(1.0, 320.0 / max(1, max_side))
    sw = max(16, int(round(w * scale)))
    sh = max(16, int(round(h * scale)))
    small = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA)

    k = max(9, int(round(min(sw, sh) * 0.075)))
    if k % 2 == 0:
        k += 1
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))

    if is_light_bg:
        # Dilation expands bright paper over dark/colored ink strokes
        env = cv2.dilate(small, kernel)
    else:
        # Erosion expands dark backdrop over bright strokes
        env = cv2.erode(small, kernel)

    blur_k = max(5, k // 2)
    if blur_k % 2 == 0:
        blur_k += 1
    env = cv2.GaussianBlur(env, (blur_k, blur_k), 0)

    # Blend conservatively with global background color so very large solid logos don't distort envelope
    small_lab = cv2.cvtColor(env, cv2.COLOR_BGR2LAB).astype(np.float32)
    glob_lab = cv2.cvtColor(
        global_bg_bgr.astype(np.uint8).reshape(1, 1, 3), cv2.COLOR_BGR2LAB
    ).astype(np.float32)[0, 0]
    dev = np.linalg.norm(small_lab - glob_lab, axis=2)
    # Where local envelope deviates strongly from border background (e.g. inside a thick solid logo),
    # fall back cleanly to the global border background color!
    blend_w = np.clip((dev - 18.0) / 28.0, 0.0, 1.0)[..., None]
    env_f = env.astype(np.float32) * (1.0 - blend_w) + global_bg_bgr.astype(np.float32) * blend_w
    local_bg = cv2.resize(env_f.astype(np.uint8), (w, h), interpolation=cv2.INTER_LINEAR)
    return local_bg


def compute_weighted_lab_distance(
    bgr: np.ndarray,
    bg_bgr: np.ndarray,
    chroma_weight: float = 1.65,
    lightness_weight: float = 1.15,
) -> np.ndarray:
    """Compute perceptual color distance that strongly boosts purple, blue, red, and dark ink.

    OpenCV LAB: L in [0,255], a,b in [0,255] centered at 128.
    Weighting chroma (a*, b*) higher ensures medium-light purple/blue/red ink strokes are
    never confused with neutral grey/white paper shadows.
    """
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    bg_lab = cv2.cvtColor(bg_bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    dl = (lab[:, :, 0] - bg_lab[:, :, 0]) * lightness_weight
    da = (lab[:, :, 1] - bg_lab[:, :, 1]) * chroma_weight
    db = (lab[:, :, 2] - bg_lab[:, :, 2]) * chroma_weight
    return np.sqrt(dl * dl + da * da + db * db)


def decontaminate_edges(
    rgb: np.ndarray,
    alpha: np.ndarray,
    bg_rgb: np.ndarray,
    strength: float = 0.85,
) -> np.ndarray:
    """Remove background color contamination (white/grey halos) from semi-transparent edge pixels.

    Solves the compositing equation C = alpha * F + (1 - alpha) * B for true foreground color F:
        F = clip((C - (1 - alpha) * B) / alpha, 0, 255)
    """
    strength = float(np.clip(strength, 0.0, 1.0))
    if strength <= 0.01:
        return rgb

    a = alpha.astype(np.float32) / 255.0
    # Apply only on transition pixels (strictly 0.02 < a < 0.98) so solid interiors stay 100% untouched
    edge_mask = (a > 0.02) & (a < 0.98)
    if not np.any(edge_mask):
        return rgb

    out = rgb.astype(np.float32).copy()
    bg_f = bg_rgb.astype(np.float32).reshape(1, 1, 3) if bg_rgb.ndim == 1 else bg_rgb.astype(np.float32)
    if bg_f.shape[:2] != rgb.shape[:2]:
        bg_f = np.broadcast_to(bg_f, rgb.shape)

    ae = a[edge_mask][..., None]
    # Clamp denominator gently to avoid amplifying JPEG compression noise at very low alpha
    denom = np.maximum(ae, 0.12)
    unmixed = (out[edge_mask] - (1.0 - ae) * bg_f[edge_mask]) / denom
    unmixed = np.clip(unmixed, 0.0, 255.0)
    out[edge_mask] = out[edge_mask] * (1.0 - strength) + unmixed * strength
    return np.round(out).astype(np.uint8)


def _protect_ink_strokes(bgr: np.ndarray, alpha: np.ndarray, bg_bgr: np.ndarray) -> np.ndarray:
    """Boost alpha on strongly colored (purple/blue/red/green) or dark ink pixels so thin strokes never vanish."""
    h, w = bgr.shape[:2]
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV).astype(np.float32)
    sat = hsv[:, :, 1]
    val = hsv[:, :, 2]

    bg_hsv = cv2.cvtColor(
        np.median(bg_bgr.reshape(-1, 3), axis=0).astype(np.uint8).reshape(1, 1, 3),
        cv2.COLOR_BGR2HSV,
    )[0, 0].astype(np.float32)

    out = alpha.copy()
    # Colored ink (purple/blue/red/green) against low-saturation paper/neutral background
    if bg_hsv[1] < 45.0:
        color_ink = sat > 55.0
        if np.any(color_ink):
            boost = np.clip((sat[color_ink] - 50.0) / 80.0, 0.0, 1.0) * 255.0
            out[color_ink] = np.maximum(out[color_ink], boost.astype(np.uint8))

    # Dark ink (black/charcoal/deep navy) against bright paper background
    if bg_hsv[2] > 165.0:
        dark_ink = val < 120.0
        if np.any(dark_ink):
            boost = np.clip((125.0 - val[dark_ink]) / 75.0, 0.0, 1.0) * 255.0
            out[dark_ink] = np.maximum(out[dark_ink], boost.astype(np.uint8))

    return out


def _remove_tiny_speckles_safe(alpha: np.ndarray, min_speckle_area: int = 0) -> np.ndarray:
    """Clean negligible noise in empty background WITHOUT erasing thin strokes or punctuation."""
    out = alpha.copy()
    out[out < 6] = 0
    out[out > 249] = 255

    if min_speckle_area > 0:
        # Remove only genuinely isolated dust dots whose max area <= min_speckle_area
        fg_bin = (out > 20).astype(np.uint8)
        num, labels, stats, _ = cv2.connectedComponentsWithStats(fg_bin, connectivity=8)
        for i in range(1, num):
            area = int(stats[i, cv2.CC_STAT_AREA])
            if area <= min_speckle_area:
                out[labels == i] = 0
    return out


def smooth_alpha_boundary(alpha: np.ndarray, strength: int = 1) -> np.ndarray:
    """Stroke-preserving edge-only anti-aliasing.

    Softens jagged stair-steps along transitions WITHOUT weakening 1-2px thin signature strokes
    or crisp logo letterforms (classic Gaussian blur alone cuts a 1px stroke's opacity in half!).
    """
    strength = int(np.clip(strength, 0, 4))
    if strength == 0:
        return alpha
    ksize = strength * 2 + 1
    blurred = cv2.GaussianBlur(alpha, (ksize, ksize), 0)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    fg_bin = (alpha > 15).astype(np.uint8)
    band = (cv2.dilate(fg_bin, kernel, iterations=1) - cv2.erode(fg_bin, kernel, iterations=1)) > 0
    out = alpha.copy()
    if not np.any(band):
        return out

    # Preserve solid foreground / thin ink strokes at full density; smooth outer transition rim
    orig_b = alpha[band].astype(np.float32)
    blur_b = blurred[band].astype(np.float32)
    solid_stroke = orig_b >= 200.0
    blended = blur_b.copy()
    blended[solid_stroke] = np.maximum(orig_b[solid_stroke] * 0.92 + blur_b[solid_stroke] * 0.08, 225.0)
    # Prevent creating wispy grey fog on strictly zero-alpha background corners far from real edges
    empty_bg = orig_b < 8.0
    blended[empty_bg] = blur_b[empty_bg] * 0.65
    out[band] = np.clip(np.round(blended), 0, 255).astype(np.uint8)
    return out


def is_logo_or_signature_like(bgr: np.ndarray) -> bool:
    """Detect logos, stamps, circular seals, signatures, and scanned ink on uniform/paper backdrops."""
    _, std_dist, median_bgr = estimate_bg_color_lab(bgr)
    median_lab = cv2.cvtColor(median_bgr.astype(np.uint8).reshape(1, 1, 3), cv2.COLOR_BGR2LAB)[0, 0]
    lightness = float(median_lab[0])
    if std_dist > 24.0:
        return False

    dist = compute_weighted_lab_distance(
        bgr, np.broadcast_to(median_bgr.astype(np.uint8).reshape(1, 1, 3), bgr.shape)
    )
    bg_ratio = float(np.mean(dist < 30.0))
    if lightness > 165.0 and std_dist < 20.0 and 0.25 <= bg_ratio <= 0.996:
        return True
    if std_dist < 10.0 and 0.35 <= bg_ratio <= 0.996:
        return True
    return False


def remove_logo_signature_precision(
    rgb: np.ndarray,
    tolerance: int = 34,
    edge_smooth: int = 1,
    remove_interior: bool = True,
    decontaminate: bool = True,
    decontam_strength: float = 0.85,
    target_bg_rgb: Optional[np.ndarray] = None,
    despeckle: int = 0,
    use_local_bg: bool = True,
) -> Tuple[np.ndarray, str]:
    """High-precision background removal for logos, circular seals, stamps, signatures, and scans.

    Features:
    - Local paper background estimation (handles uneven shadows/lighting in scans)
    - Chroma-weighted CIELAB ΔE (protects purple, blue, red, and black ink strokes)
    - NO aggressive morphological erosion (thin signature strokes stay razor sharp)
    - Option to remove ALL background (inner seal centers, letter counters, gaps) OR outer-only
    - Color decontamination unmixing eliminates white/grey halos on anti-aliased edges
    """
    h, w = rgb.shape[:2]
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)

    if target_bg_rgb is not None:
        global_bg_bgr = target_bg_rgb[::-1].astype(np.uint8)
        bg_is_light = float(np.mean(target_bg_rgb)) > 140.0
        local_bg_bgr = np.broadcast_to(global_bg_bgr.reshape(1, 1, 3), bgr.shape).copy()
        engine_label = "color-precision-matte"
    else:
        median_lab, _, median_bgr = estimate_bg_color_lab(bgr)
        global_bg_bgr = np.clip(np.round(median_bgr), 0, 255).astype(np.uint8)
        bg_is_light = float(median_lab[0]) > 140.0
        if use_local_bg:
            local_bg_bgr = estimate_local_background_bgr(bgr, global_bg_bgr, bg_is_light)
        else:
            local_bg_bgr = np.broadcast_to(global_bg_bgr.reshape(1, 1, 3), bgr.shape).copy()
        engine_label = "logo-signature-precision"

    # Compute perceptual chroma-weighted ΔE distance from local background
    dist = compute_weighted_lab_distance(bgr, local_bg_bgr, chroma_weight=1.75, lightness_weight=1.15)

    # Tolerance [1..100] mapped cleanly to perceptual ΔE ramp
    # Low ramp = definitely background (alpha=0); High ramp = definitely foreground (alpha=255)
    t = float(np.clip(tolerance, 1, 100))
    low_t = t * 0.65 + 4.0
    # Transition width scales mildly with edge_smooth to keep thin strokes crisp
    spread = max(14.0, t * 0.68 + edge_smooth * 5.0)
    high_t = low_t + spread

    soft_alpha = np.clip((dist - low_t) / max(1.0, high_t - low_t), 0.0, 1.0)
    # Apply gentle gamma curve to make dark/colored strokes firmer while keeping paper cleanly 0
    soft_alpha = np.power(soft_alpha, 0.85)
    alpha_all = np.round(soft_alpha * 255.0).astype(np.uint8)

    # Explicitly protect colored (purple/blue/red) & dark ink strokes
    alpha_all = _protect_ink_strokes(bgr, alpha_all, local_bg_bgr)

    if remove_interior:
        # Remove outer background AND inner circular areas, letter counters (O, A, B, e, etc.), and gaps
        alpha = alpha_all
        engine_label = f"{engine_label}+interior"
    else:
        # Outer-only mode: remove only border-connected background; preserve enclosed interiors for user choice
        bg_candidate = (alpha_all < 180).astype(np.uint8)
        num, labels = cv2.connectedComponents(bg_candidate, connectivity=4)
        border_labels = set()
        border_labels.update(np.unique(labels[0, :]).tolist())
        border_labels.update(np.unique(labels[-1, :]).tolist())
        border_labels.update(np.unique(labels[:, 0]).tolist())
        border_labels.update(np.unique(labels[:, -1]).tolist())
        border_labels.discard(0)

        outer_bg_mask = np.isin(labels, list(border_labels))
        # Expand 1-2 px into anti-aliased transition band around the outer border ONLY
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        edge_zone = (cv2.dilate(outer_bg_mask.astype(np.uint8), kernel, iterations=2) > 0)
        alpha = np.full((h, w), 255, dtype=np.uint8)
        alpha[outer_bg_mask] = alpha_all[outer_bg_mask]
        alpha[edge_zone] = np.minimum(alpha[edge_zone], alpha_all[edge_zone])
        engine_label = f"{engine_label}-outer"

    alpha = _remove_tiny_speckles_safe(alpha, min_speckle_area=max(0, int(despeckle)))
    if edge_smooth > 0:
        alpha = smooth_alpha_boundary(alpha, strength=edge_smooth)

    out_rgb = rgb.copy()
    if decontaminate:
        bg_rgb_field = cv2.cvtColor(local_bg_bgr, cv2.COLOR_BGR2RGB)
        out_rgb = decontaminate_edges(out_rgb, alpha, bg_rgb_field, strength=decontam_strength)

    out_rgba = np.dstack([out_rgb, alpha])
    return out_rgba, engine_label


def remove_color_precision(
    rgb: np.ndarray,
    target_bg_rgb: np.ndarray,
    tolerance: int = 32,
    edge_smooth: int = 1,
    contiguous: bool = False,
    decontaminate: bool = True,
    decontam_strength: float = 0.85,
) -> Tuple[np.ndarray, str]:
    """Eyedropper Color Removal Mode: remove pixels matching user-selected background color."""
    if contiguous:
        h, w = rgb.shape[:2]
        bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
        lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB)
        target_bgr = target_bg_rgb[::-1].astype(np.uint8).reshape(1, 1, 3)
        target_lab = cv2.cvtColor(target_bgr, cv2.COLOR_BGR2LAB)[0, 0].astype(np.float32)

        dist = compute_weighted_lab_distance(
            bgr, np.broadcast_to(target_bgr, bgr.shape), chroma_weight=1.6, lightness_weight=1.15
        )
        t = float(np.clip(tolerance, 1, 100))
        tol_dist = t * 0.72 + 8.0
        lo_up = (
            int(np.clip(tol_dist * 0.85, 3, 85)),
            int(np.clip(tol_dist * 0.65, 3, 70)),
            int(np.clip(tol_dist * 0.65, 3, 70)),
        )
        ff_mask = np.zeros((h + 2, w + 2), dtype=np.uint8)
        flags = 4 | cv2.FLOODFILL_MASK_ONLY | cv2.FLOODFILL_FIXED_RANGE | (255 << 8)
        step = max(1, min(h, w) // 64)
        seeds: List[Tuple[int, int]] = []
        for x in range(0, w, step):
            if dist[0, x] <= tol_dist:
                seeds.append((x, 0))
            if dist[h - 1, x] <= tol_dist:
                seeds.append((x, h - 1))
        for y in range(0, h, step):
            if dist[y, 0] <= tol_dist:
                seeds.append((0, y))
            if dist[y, w - 1] <= tol_dist:
                seeds.append((w - 1, y))
        for sx, sy in seeds:
            if ff_mask[sy + 1, sx + 1] == 0:
                cv2.floodFill(lab, ff_mask, (sx, sy), 0, lo_up, lo_up, flags)

        outer_bg = ff_mask[1:-1, 1:-1] > 0
        alpha = np.where(outer_bg, 0, 255).astype(np.uint8)
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        edge_zone = (cv2.dilate(outer_bg.astype(np.uint8), kernel, iterations=2) > 0) & (~outer_bg)
        if np.any(edge_zone):
            soft = np.clip((dist[edge_zone] - tol_dist * 0.72) / max(1.0, tol_dist * 0.75), 0.0, 1.0)
            alpha[edge_zone] = np.minimum(alpha[edge_zone], np.round(soft * 255.0).astype(np.uint8))

        alpha = _remove_tiny_speckles_safe(alpha)
        if edge_smooth > 0:
            alpha = smooth_alpha_boundary(alpha, strength=edge_smooth)
        out_rgb = decontaminate_edges(rgb, alpha, target_bg_rgb, strength=decontam_strength) if decontaminate else rgb
        return np.dstack([out_rgb, alpha]), "color-removal-contiguous"

    return remove_logo_signature_precision(
        rgb=rgb,
        tolerance=tolerance,
        edge_smooth=edge_smooth,
        remove_interior=True,
        decontaminate=decontaminate,
        decontam_strength=decontam_strength,
        target_bg_rgb=target_bg_rgb,
        use_local_bg=False,
    )


def apply_grabcut_refinement(
    bgr: np.ndarray, initial_alpha: np.ndarray, iterations: int = 3
) -> np.ndarray:
    """Safely refine uncertain object boundaries with OpenCV GrabCut while protecting strong ink/FG."""
    h, w = bgr.shape[:2]
    # Run GrabCut on downscaled image for speed & stability on high-res photos/logos
    max_side = max(h, w)
    scale = min(1.0, 720.0 / max(1, max_side))
    sw = max(32, int(round(w * scale)))
    sh = max(32, int(round(h * scale)))

    small_bgr = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA) if scale < 1.0 else bgr
    small_a = cv2.resize(initial_alpha, (sw, sh), interpolation=cv2.INTER_LINEAR) if scale < 1.0 else initial_alpha

    gc_mask = np.full((sh, sw), cv2.GC_PR_BGD, dtype=np.uint8)
    gc_mask[small_a < 15] = cv2.GC_BGD
    gc_mask[(small_a >= 15) & (small_a < 128)] = cv2.GC_PR_BGD
    gc_mask[(small_a >= 128) & (small_a < 235)] = cv2.GC_PR_FGD
    gc_mask[small_a >= 235] = cv2.GC_FGD

    # GrabCut requires both FG and BG seeds to exist
    has_fg = np.any((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD))
    has_bg = np.any((gc_mask == cv2.GC_BGD) | (gc_mask == cv2.GC_PR_BGD))
    if not (has_fg and has_bg):
        return initial_alpha

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(small_bgr, gc_mask, None, bgd_model, fgd_model, iterations, cv2.GC_INIT_WITH_MASK)
    except Exception:
        return initial_alpha

    gc_fg = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    if scale < 1.0:
        gc_fg = cv2.resize(gc_fg, (w, h), interpolation=cv2.INTER_LINEAR)

    # Combine conservatively: preserve original soft edges where rembg already had confident foreground
    refined = initial_alpha.copy()
    uncertain = (initial_alpha >= 20) & (initial_alpha <= 235)
    refined[uncertain] = np.round(
        initial_alpha[uncertain].astype(np.float32) * 0.55 + gc_fg[uncertain].astype(np.float32) * 0.45
    ).astype(np.uint8)
    return refined


def remove_advanced_precision_hybrid(
    rgb: np.ndarray,
    ai_alpha: np.ndarray,
    tolerance: int = 34,
    edge_smooth: int = 1,
    remove_interior: bool = True,
    decontaminate: bool = True,
    decontam_strength: float = 0.85,
    use_grabcut: bool = True,
) -> Tuple[np.ndarray, str]:
    """Hybrid Advanced Precision Mode: combines rembg AI + GrabCut + LAB ΔE matting + decontamination.

    Prioritizes foreground preservation — thin ink strokes & purple/blue/black details dropped by
    rembg are rescued via perceptual LAB contrast against the local background!
    """
    bgr = cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)
    median_lab, std_dist, median_bgr = estimate_bg_color_lab(bgr, alpha=ai_alpha)
    uniform_bg = std_dist < 26.0
    bg_is_light = float(median_lab[0]) > 140.0

    global_bg_bgr = np.clip(np.round(median_bgr), 0, 255).astype(np.uint8)
    local_bg_bgr = estimate_local_background_bgr(bgr, global_bg_bgr, bg_is_light)

    if uniform_bg:
        # Compute precision logo/ink matte
        prec_rgba, _ = remove_logo_signature_precision(
            rgb=rgb,
            tolerance=tolerance,
            edge_smooth=0,
            remove_interior=remove_interior,
            decontaminate=False,
            use_local_bg=True,
        )
        prec_alpha = prec_rgba[:, :, 3]

        if remove_interior:
            # Hybrid fusion:
            # - Where color distance is very clearly background paper -> clean transparency (kills interior holes & letter gaps!)
            # - Where color distance shows ink/colored strokes -> RESCUE foreground even if rembg dropped it!
            dist = compute_weighted_lab_distance(bgr, local_bg_bgr, chroma_weight=1.75, lightness_weight=1.15)
            t = float(np.clip(tolerance, 1, 100))
            clear_bg = dist < (t * 0.55 + 4.0)
            strong_fg = prec_alpha > 190

            fused = np.maximum(ai_alpha, prec_alpha)
            fused[clear_bg] = np.minimum(fused[clear_bg], prec_alpha[clear_bg])
            fused[strong_fg] = np.maximum(fused[strong_fg], prec_alpha[strong_fg])
        else:
            # Outer-only hybrid: rescue missing ink strokes, keep rembg outer mask crisp
            fused = np.maximum(ai_alpha, prec_alpha)
            if use_grabcut:
                fused = apply_grabcut_refinement(bgr, fused, iterations=2)
        engine_label = "hybrid-ai+precision+decontam"
    else:
        fused = ai_alpha.copy()
        if use_grabcut:
            fused = apply_grabcut_refinement(bgr, fused, iterations=3)
        fused = _protect_ink_strokes(bgr, fused, local_bg_bgr)
        engine_label = "hybrid-ai+grabcut"

    fused = _remove_tiny_speckles_safe(fused)
    if edge_smooth > 0:
        fused = smooth_alpha_boundary(fused, strength=edge_smooth)

    out_rgb = rgb.copy()
    if decontaminate:
        bg_rgb_field = cv2.cvtColor(local_bg_bgr, cv2.COLOR_BGR2RGB)
        out_rgb = decontaminate_edges(out_rgb, fused, bg_rgb_field, strength=decontam_strength)

    return np.dstack([out_rgb, fused]), engine_label
