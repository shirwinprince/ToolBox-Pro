import json
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.services import image_service
from app.utils.file_utils import (
    ALLOWED_IMAGE_EXTENSIONS,
    cleanup_paths,
    get_stem,
    make_download_response,
    save_upload_file,
)

router = APIRouter(prefix="/images", tags=["Image Tools"])


@router.post("/remove-background", summary="Remove image background using hybrid AI, CV matting & color decontamination")
async def remove_bg_endpoint(
    file: UploadFile = File(...),
    bg_color: Optional[str] = Form(None),
    alpha_matting: bool = Form(False),
    model: Optional[str] = Form(None),
    content_type: str = Form("auto"),
    edge_smooth: int = Form(1),
    tolerance: int = Form(34),
    remove_interior: Optional[bool] = Form(None),
    decontaminate: bool = Form(True),
    target_color: Optional[str] = Form(None),
    contiguous: bool = Form(False),
    despeckle: int = Form(0),
    use_grabcut: bool = Form(True),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.remove_background(
            in_path,
            bg_color=bg_color,
            alpha_matting=alpha_matting,
            model_name=model,
            content_type=content_type,
            edge_smooth=edge_smooth,
            tolerance=tolerance,
            remove_interior=remove_interior,
            decontaminate=decontaminate,
            target_color=target_color or None,
            contiguous=contiguous,
            despeckle=despeckle,
            use_grabcut=use_grabcut,
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}_no_bg.png",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
            "X-Model-Used": meta["model"],
            "X-Engine-Mode": meta["engine_mode"],
            "X-Interior-Regions": meta["interior_regions"],
            "X-Alpha-Coverage": meta["alpha_coverage"],
        },
    )


@router.post(
    "/detect-interior-regions",
    summary="Detect enclosed interior background regions inside seals, stamps, logos, and objects",
)
async def detect_interior_regions_endpoint(
    file: UploadFile = File(...),
    original_file: Optional[UploadFile] = File(None),
    tolerance: int = Form(36),
    min_area: int = Form(80),
    max_regions: int = Form(40),
):
    in_path, _, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    orig_path = None
    try:
        if original_file is not None and original_file.filename:
            orig_path, _, _ = await save_upload_file(original_file, ALLOWED_IMAGE_EXTENSIONS)
        return image_service.detect_interior_regions(
            current_path=in_path,
            original_path=orig_path,
            tolerance=tolerance,
            min_area=min_area,
            max_regions=max_regions,
        )
    finally:
        cleanup_paths([in_path, orig_path])


@router.post(
    "/magic-erase",
    summary="Remove or restore user-selected connected regions using OpenCV LAB flood fill",
)
async def magic_erase_endpoint(
    file: UploadFile = File(...),
    regions: str = Form(...),
    original_file: Optional[UploadFile] = File(None),
    default_tolerance: int = Form(28),
    edge_feather: int = Form(1),
    bg_color: Optional[str] = Form(None),
    filename: Optional[str] = Form(None),
):
    try:
        parsed_regions = json.loads(regions)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid regions JSON: {exc}") from exc

    if not isinstance(parsed_regions, list):
        raise HTTPException(status_code=400, detail="Regions payload must be a JSON list.")

    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    orig_path = None
    try:
        if original_file is not None and original_file.filename:
            orig_path, _, _ = await save_upload_file(original_file, ALLOWED_IMAGE_EXTENSIONS)
        out_path, mime, meta = image_service.magic_erase_regions(
            current_path=in_path,
            regions=parsed_regions,
            original_path=orig_path,
            default_tolerance=default_tolerance,
            edge_feather=edge_feather,
            bg_color=bg_color,
        )
    except Exception:
        cleanup_paths([in_path, orig_path])
        raise

    stem = get_stem(filename or orig_name, "image")
    if stem.endswith("_no_bg"):
        out_name = f"{stem}.png"
    else:
        out_name = f"{stem}_no_bg.png"

    return make_download_response(
        out_path,
        out_name,
        mime,
        cleanup=[in_path, orig_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
            "X-Regions-Applied": meta["regions_applied"],
            "X-Pixels-Removed": meta["pixels_removed"],
            "X-Alpha-Coverage": meta["alpha_coverage"],
        },
    )


@router.post("/compress", summary="Compress image with quality and dimension control")
async def compress_endpoint(
    file: UploadFile = File(...),
    quality: int = Form(75),
    output_format: Optional[str] = Form(None),
    max_width: Optional[int] = Form(None),
    max_height: Optional[int] = Form(None),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.compress_image(
            in_path,
            quality=quality,
            output_format=output_format or None,
            max_width=max_width or None,
            max_height=max_height or None,
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}_compressed{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Original-Size": meta["original_size"],
            "X-Output-Size": meta["compressed_size"],
            "X-Saved-Percent": meta["saved_percent"],
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
        },
    )


@router.post("/convert", summary="Convert image to JPG, PNG, or WEBP")
async def convert_endpoint(
    file: UploadFile = File(...),
    target_format: str = Form("png"),
    quality: int = Form(92),
    bg_color: str = Form("#FFFFFF"),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.convert_image(
            in_path, target_format=target_format, quality=quality, bg_color=bg_color
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
            "X-Output-Size": meta["size"],
        },
    )


@router.post("/resize", summary="Resize image by pixels or percentage")
async def resize_endpoint(
    file: UploadFile = File(...),
    width: Optional[int] = Form(None),
    height: Optional[int] = Form(None),
    percentage: Optional[float] = Form(None),
    maintain_aspect: bool = Form(True),
    quality: int = Form(92),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.resize_image(
            in_path,
            width=width or None,
            height=height or None,
            percentage=percentage or None,
            maintain_aspect=maintain_aspect,
            quality=quality,
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}_{meta['width']}x{meta['height']}{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
            "X-Original-Width": meta["original_width"],
            "X-Original-Height": meta["original_height"],
        },
    )


@router.post("/crop", summary="Crop image to specified rectangle")
async def crop_endpoint(
    file: UploadFile = File(...),
    x: int = Form(0),
    y: int = Form(0),
    width: int = Form(...),
    height: int = Form(...),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.crop_image(in_path, x=x, y=y, width=width, height=height)
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}_cropped{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
        },
    )


@router.post("/rotate", summary="Rotate and flip an image")
async def rotate_endpoint(
    file: UploadFile = File(...),
    angle: float = Form(90),
    flip_horizontal: bool = Form(False),
    flip_vertical: bool = Form(False),
    expand: bool = Form(True),
    bg_color: str = Form("#FFFFFF"),
):
    in_path, orig_name, _ = await save_upload_file(file, ALLOWED_IMAGE_EXTENSIONS)
    try:
        out_path, mime, meta = image_service.rotate_image(
            in_path,
            angle=angle,
            flip_horizontal=flip_horizontal,
            flip_vertical=flip_vertical,
            expand=expand,
            bg_color=bg_color,
        )
    except Exception:
        cleanup_paths([in_path])
        raise
    stem = get_stem(orig_name, "image")
    return make_download_response(
        out_path,
        f"{stem}_rotated{meta['extension']}",
        mime,
        cleanup=[in_path],
        extra_headers={
            "X-Image-Width": meta["width"],
            "X-Image-Height": meta["height"],
        },
    )


@router.post("/to-pdf", summary="Convert one or more images into a single PDF")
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
        out_path, mime, meta = image_service.images_to_pdf(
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
