import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import document, file, image, pdf, productivity, text
from app.utils.file_utils import cleanup_old_temp_files

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("toolbox-pro")


async def _periodic_cleanup():
    while True:
        try:
            removed = cleanup_old_temp_files()
            if removed:
                logger.info("Cleaned up %d stale temporary item(s).", removed)
        except Exception as exc:
            logger.warning("Temp cleanup error: %s", exc)
        await asyncio.sleep(300)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.temp_path.mkdir(parents=True, exist_ok=True)
    cleanup_old_temp_files()
    task = asyncio.create_task(_periodic_cleanup())
    logger.info("%s v%s started.", settings.app_name, settings.app_version)
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    logger.info("%s shutting down.", settings.app_name)


settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Production-ready REST API powering **ToolBox Pro** — real image processing, "
        "PDF manipulation, document conversion, file utilities, text tools, and productivity calculators."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=settings.cors_origin_regex or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[
        "Content-Disposition",
        "X-Filename",
        "X-Original-Size",
        "X-Output-Size",
        "X-Saved-Percent",
        "X-Image-Width",
        "X-Image-Height",
        "X-Original-Width",
        "X-Original-Height",
        "X-Model-Used",
        "X-Engine-Mode",
        "X-Interior-Regions",
        "X-Pixels-Removed",
        "X-Regions-Applied",
        "X-Alpha-Coverage",
        "X-Page-Count",
        "X-Total-Pages",
        "X-Merged-Files",
        "X-Parts-Count",
        "X-Rotated-Pages",
        "X-Extracted-Pages",
        "X-Images-Recompressed",
        "X-DPI",
        "X-Tables-Found",
        "X-Conversion-Engine",
        "X-File-Count",
    ],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected server error occurred. Please try again."},
    )


API_PREFIX = "/api"
app.include_router(image.router, prefix=API_PREFIX)
app.include_router(pdf.router, prefix=API_PREFIX)
app.include_router(document.router, prefix=API_PREFIX)
app.include_router(file.router, prefix=API_PREFIX)
app.include_router(text.router, prefix=API_PREFIX)
app.include_router(productivity.router, prefix=API_PREFIX)


@app.get("/", tags=["Health"])
async def root():
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/api/health", tags=["Health"])
async def health_check():
    def _has(mod: str) -> bool:
        import importlib.util
        return importlib.util.find_spec(mod) is not None

    libreoffice = settings.find_libreoffice()
    return {
        "status": "ok",
        "version": settings.app_version,
        "max_file_size_mb": settings.max_file_size_mb,
        "engines": {
            "pillow": _has("PIL"),
            "opencv": _has("cv2"),
            "rembg": _has("rembg"),
            "onnxruntime": _has("onnxruntime"),
            "pymupdf": _has("fitz"),
            "pypdf": _has("pypdf"),
            "pdf2docx": _has("pdf2docx"),
            "python_docx": _has("docx"),
            "openpyxl": _has("openpyxl"),
            "python_pptx": _has("pptx"),
            "reportlab": _has("reportlab"),
            "qrcode": _has("qrcode"),
            "python_barcode": _has("barcode"),
            "libreoffice": bool(libreoffice),
            "libreoffice_path": libreoffice,
        },
    }
