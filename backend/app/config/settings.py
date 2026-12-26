from functools import lru_cache
from pathlib import Path
from typing import List
import os
import shutil

from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ToolBox Pro API"
    app_version: str = "1.0.0"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8000

    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173"
    )
    cors_origin_regex: str = ""

    max_file_size_mb: int = 50
    max_total_upload_mb: int = 100
    temp_dir: str = "temp"
    temp_file_ttl_seconds: int = 600

    rembg_model: str = "u2netp"

    libreoffice_path: str = ""
    libreoffice_timeout_seconds: int = 90

    max_pdf_pages: int = 300
    max_zip_files: int = 200
    max_zip_uncompressed_mb: int = 200
    max_image_pixels: int = 50_000_000

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def temp_path(self) -> Path:
        p = Path(self.temp_dir)
        if not p.is_absolute():
            p = BASE_DIR / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_total_upload_bytes(self) -> int:
        return self.max_total_upload_mb * 1024 * 1024

    @property
    def max_zip_uncompressed_bytes(self) -> int:
        return self.max_zip_uncompressed_mb * 1024 * 1024

    def find_libreoffice(self) -> str | None:
        if self.libreoffice_path and Path(self.libreoffice_path).exists():
            return self.libreoffice_path
        for cmd in ("soffice", "libreoffice"):
            found = shutil.which(cmd)
            if found:
                return found
        candidates = [
            r"C:\Program Files\LibreOffice\program\soffice.exe",
            r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
            "/usr/bin/libreoffice",
            "/usr/bin/soffice",
            "/Applications/LibreOffice.app/Contents/MacOS/soffice",
        ]
        for candidate in candidates:
            if os.path.exists(candidate):
                return candidate
        return None


@lru_cache()
def get_settings() -> Settings:
    return Settings()
