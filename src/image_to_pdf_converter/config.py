"""Application configuration, ownership metadata, and constants for Image to PDF Converter."""

from __future__ import annotations

from pathlib import Path

APP_TITLE = "Image to PDF Converter"
APP_SUBTITLE = "FrameForge — Image to PDF Studio"
APP_VERSION = "1.1.0"
AUTHOR = "Akshay Budarapu"
GITHUB_USERNAME = "Akshay-Budarapu"
GITHUB_PROFILE_URL = "https://github.com/Akshay-Budarapu"
COPYRIGHT_LINE = "Copyright (c) 2026 Akshay Budarapu"

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ICON_PATH = REPO_ROOT / "assets" / "icons" / "image_to_pdf_converter.png"

DEFAULT_MAX_IMAGE_PIXELS = 89_478_485  # Pillow safe default (~89.5 MP); never disabled globally
MAX_FILENAME_LENGTH = 150
