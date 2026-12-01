"""Core image validation, normalization, layout composition, and atomic multi-page PDF export.

Design & Safety Guarantees:
- Offline-only local processing; source images are never modified or overwritten.
- Pillow's decompression-bomb protection remains deliberately enabled (never set to None).
- Animated GIF and multi-page TIFF files default to frame 0 (`include_all_frames=False`)
  for predictable 1-file-to-1-page output, with explicit opt-in for all frames.
- Writes atomically to a temporary file in the destination folder, verifies the finished
  PDF (`verify_pdf_output`), and only then replaces the target path. On failure or
  cancellation, only the temporary file created by this run is removed.
- Images are raster-embedded into PDF pages; no OCR or searchable text layer is claimed.
"""

from __future__ import annotations

import re
import threading
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from image_to_pdf_converter.config import DEFAULT_MAX_IMAGE_PIXELS, MAX_FILENAME_LENGTH

try:
    from PIL import Image, ImageOps, ImageSequence, UnidentifiedImageError

    # Explicitly ensure Pillow decompression-bomb protection stays active.
    if Image.MAX_IMAGE_PIXELS is None:
        Image.MAX_IMAGE_PIXELS = DEFAULT_MAX_IMAGE_PIXELS
except ImportError:  # pragma: no cover
    Image = None  # type: ignore[assignment]
    ImageOps = None  # type: ignore[assignment]
    ImageSequence = None  # type: ignore[assignment]
    UnidentifiedImageError = OSError  # type: ignore[assignment,misc]

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tiff", ".tif", ".gif"}
)

# Paper sizes in millimeters (width, height in portrait orientation)
PAPER_SIZES_MM: dict[str, tuple[float, float]] = {
    "A4": (210.0, 297.0),
    "Letter": (215.9, 279.4),
}

WINDOWS_RESERVED_STEMS: frozenset[str] = frozenset(
    {
        "CON", "PRN", "AUX", "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }
)


class ImageConversionError(Exception):
    """Raised when an image cannot be validated or converted into a PDF."""


class ConversionCancelledError(ImageConversionError):
    """Raised when the user cancels an in-progress batch conversion."""


@dataclass(frozen=True)
class PageLayoutOptions:
    """Layout configuration for PDF page generation."""

    page_size: str = "Original"      # "Original" | "A4" | "Letter"
    orientation: str = "Auto"        # "Auto" | "Portrait" | "Landscape"
    margin_mm: float = 10.0          # 0..40 mm (applies when page_size != "Original")
    dpi: int = 150                   # 72..300 DPI
    include_all_frames: bool = False

    def validate(self) -> None:
        if self.page_size not in ("Original", *PAPER_SIZES_MM.keys()):
            raise ValueError(f"Unsupported page size: {self.page_size}")
        if self.orientation not in ("Auto", "Portrait", "Landscape"):
            raise ValueError(f"Unsupported orientation: {self.orientation}")
        if isinstance(self.margin_mm, bool) or not (0.0 <= float(self.margin_mm) <= 40.0):
            raise ValueError("Margin must be between 0 and 40 mm.")
        if isinstance(self.dpi, bool) or not isinstance(self.dpi, int) or not (72 <= self.dpi <= 300):
            raise ValueError("DPI must be an integer between 72 and 300.")


@dataclass(frozen=True)
class PdfMetadata:
    """Optional explicit user-provided PDF metadata (never silently populated)."""

    title: str = ""
    author: str = ""
    subject: str = ""


def is_supported_extension(path: Path) -> bool:
    return path.suffix.lower() in SUPPORTED_EXTENSIONS


def validate_image_file(path: Path | str) -> Path:
    """Validate that a file exists, is not a directory or empty, has a supported extension, and decodes cleanly."""
    if Image is None:
        raise ImageConversionError("Pillow is required to validate and convert images.")
    resolved = Path(path)
    if not resolved.exists():
        raise ImageConversionError(f"Image file not found: {resolved.name}")
    if not resolved.is_file():
        raise ImageConversionError(f"Path is not a regular file: {resolved.name}")
    if not is_supported_extension(resolved):
        raise ImageConversionError(
            f"Unsupported image format '{resolved.suffix}' for file '{resolved.name}'."
        )
    try:
        if resolved.stat().st_size == 0:
            raise ImageConversionError(f"Image file is empty (0 bytes): {resolved.name}")
    except OSError as exc:
        raise ImageConversionError(f"Cannot access file '{resolved.name}': {exc}") from exc

    try:
        with Image.open(resolved) as img:
            img.verify()
    except Image.DecompressionBombError as exc:
        raise ImageConversionError(
            f"Image '{resolved.name}' exceeds safe pixel limits (possible decompression bomb)."
        ) from exc
    except (UnidentifiedImageError, OSError, SyntaxError) as exc:
        raise ImageConversionError(f"Corrupted or unreadable image file: {resolved.name}") from exc
    return resolved


def normalize_image_for_pdf(img: Any) -> Any:
    """Normalize EXIF orientation and convert alpha, palette, grayscale, or CMYK cleanly to RGB."""
    transposed = ImageOps.exif_transpose(img)
    if transposed.mode in ("RGBA", "LA") or (
        transposed.mode == "P" and "transparency" in transposed.info
    ):
        rgba = transposed.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.split()[-1])
        return background
    if transposed.mode != "RGB":
        return transposed.convert("RGB")
    return transposed.copy()


def fit_image_to_page(img: Any, layout: PageLayoutOptions) -> Any:
    """Place a normalized RGB image onto the requested paper size with aspect-ratio fit and margins."""
    if layout.page_size == "Original":
        return img

    mm_w, mm_h = PAPER_SIZES_MM[layout.page_size]
    if layout.orientation == "Landscape" or (
        layout.orientation == "Auto" and img.width > img.height
    ):
        mm_w, mm_h = mm_h, mm_w

    px_w = max(1, int(round((mm_w / 25.4) * layout.dpi)))
    px_h = max(1, int(round((mm_h / 25.4) * layout.dpi)))
    margin_px = int(round((layout.margin_mm / 25.4) * layout.dpi))

    avail_w = max(1, px_w - 2 * margin_px)
    avail_h = max(1, px_h - 2 * margin_px)

    scale = min(avail_w / img.width, avail_h / img.height)
    new_w = max(1, int(round(img.width * scale)))
    new_h = max(1, int(round(img.height * scale)))

    resized = img.resize((new_w, new_h), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (px_w, px_h), (255, 255, 255))
    paste_x = (px_w - new_w) // 2
    paste_y = (px_h - new_h) // 2
    canvas.paste(resized, (paste_x, paste_y))
    resized.close()
    return canvas


def reorder_items(items: list[Path], index: int, direction: int) -> tuple[list[Path], int]:
    """Move item at index up (direction=-1) or down (direction=+1) safely without mutating input."""
    if not (0 <= index < len(items)):
        return list(items), index
    new_index = index + direction
    if not (0 <= new_index < len(items)):
        return list(items), index
    updated = list(items)
    updated[index], updated[new_index] = updated[new_index], updated[index]
    return updated, new_index


def sort_image_paths(
    items: Sequence[Path],
    by: str = "name",
    reverse: bool = False,
) -> list[Path]:
    """Sort image paths deterministically by 'name', 'size', or 'mtime' without mutating input."""
    if by == "size":
        return sorted(items, key=lambda p: (p.stat().st_size if p.is_file() else 0, p.name.lower()), reverse=reverse)
    if by == "mtime":
        return sorted(items, key=lambda p: (p.stat().st_mtime if p.is_file() else 0.0, p.name.lower()), reverse=reverse)
    return sorted(items, key=lambda p: p.name.lower(), reverse=reverse)


def collect_folder_images(folder: Path | str) -> list[Path]:
    """Return sorted supported image files from a single directory (non-recursive)."""
    root = Path(folder)
    if not root.is_dir():
        return []
    return sort_image_paths(
        [p for p in root.iterdir() if p.is_file() and is_supported_extension(p)],
        by="name",
    )


def sanitize_filename(name: str, default_stem: str = "output") -> str:
    """Sanitize a user-provided filename against path separators, control chars, and Windows reserved names."""
    # Remove control characters and forbidden filesystem characters
    cleaned = "".join(
        ch for ch in name.strip()
        if ord(ch) >= 32 and ch not in '<>:"/\\|?*\0'
    )
    cleaned = cleaned.strip(". ")
    if not cleaned:
        return default_stem

    # Split extension cleanly to validate reserved Windows device stems
    stem, dot, ext = cleaned.rpartition(".")
    if not dot:
        stem, ext = cleaned, ""
    stem = stem.strip(". ") or default_stem
    if stem.upper() in WINDOWS_RESERVED_STEMS:
        stem = f"{stem}_file"

    max_stem = max(8, MAX_FILENAME_LENGTH - (len(ext) + (1 if dot else 0)))
    stem = stem[:max_stem].rstrip(". ") or default_stem
    return f"{stem}.{ext}" if dot and ext else stem


def resolve_collision_safe_path(target: Path) -> Path:
    """Return target if unused, else append _1, _2, ... to avoid overwriting existing files."""
    if not target.exists():
        return target
    stem = target.stem
    suffix = target.suffix
    for idx in range(1, 10_000):
        candidate = target.with_name(f"{stem}_{idx}{suffix}")
        if not candidate.exists():
            return candidate
    raise ImageConversionError("Could not find an available non-colliding output filename.")


def count_pdf_pages_basic(pdf_bytes: bytes) -> int:
    """Count PDF page objects conservatively using standard /Type /Page dictionary markers."""
    return len(re.findall(rb"/Type\s*/Page(?![a-zA-Z])", pdf_bytes))


def verify_pdf_output(pdf_path: Path | str, expected_pages: int | None = None) -> bool:
    """Verify PDF exists, is non-empty, has %PDF- header, %%EOF trailer, and optional exact page count."""
    target = Path(pdf_path)
    if not target.is_file() or target.stat().st_size < 64:
        return False
    raw = target.read_bytes()
    if not (raw.startswith(b"%PDF-") and b"%%EOF" in raw[-1024:]):
        return False
    if expected_pages is not None:
        return count_pdf_pages_basic(raw) == expected_pages
    return True


def _extract_pages(img_path: Path, layout: PageLayoutOptions) -> list[Any]:
    """Open an image, extract frame 0 (or all frames if requested), normalize to RGB, and fit to page."""
    pages: list[Image.Image] = []
    with Image.open(img_path) as raw_img:
        if layout.include_all_frames and getattr(raw_img, "n_frames", 1) > 1:
            for frame in ImageSequence.Iterator(raw_img):
                norm = normalize_image_for_pdf(frame)
                fitted = fit_image_to_page(norm, layout)
                if fitted is not norm:
                    norm.close()
                pages.append(fitted)
        else:
            norm = normalize_image_for_pdf(raw_img)
            fitted = fit_image_to_page(norm, layout)
            if fitted is not norm:
                norm.close()
            pages.append(fitted)
    return pages


def convert_images_to_pdf(
    image_paths: Sequence[Path | str],
    output_path: Path | str,
    overwrite: bool = False,
    progress_callback: Callable[[int, int], None] | None = None,
    layout: PageLayoutOptions | None = None,
    metadata: PdfMetadata | None = None,
    cancel_event: threading.Event | None = None,
) -> Path:
    """Atomically convert an ordered sequence of images into a verified multi-page PDF."""
    if not image_paths:
        raise ImageConversionError("Select at least one image before exporting to PDF.")

    active_layout = layout or PageLayoutOptions()
    active_layout.validate()

    out_path = Path(output_path)
    if out_path.suffix.lower() != ".pdf":
        out_path = out_path.with_suffix(".pdf")
    if out_path.exists() and not overwrite:
        raise FileExistsError(f"Output file already exists: {out_path}")

    # Re-validate all inputs immediately before processing
    validated = [validate_image_file(p) for p in image_paths]
    resolved_out = out_path.resolve()
    for src in validated:
        if src.resolve() == resolved_out:
            raise ImageConversionError("Output PDF path cannot overwrite a source image file.")

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.parent / f".tmp_{uuid.uuid4().hex[:10]}.pdf"

    processed: list[Image.Image] = []
    total = len(validated)
    try:
        for idx, img_path in enumerate(validated, start=1):
            if cancel_event is not None and cancel_event.is_set():
                raise ConversionCancelledError("Conversion cancelled by user.")
            try:
                processed.extend(_extract_pages(img_path, active_layout))
            except Image.DecompressionBombError as exc:
                raise ImageConversionError(
                    f"Image '{img_path.name}' exceeds safe pixel limits."
                ) from exc
            except (UnidentifiedImageError, OSError) as exc:
                raise ImageConversionError(
                    f"Failed while processing '{img_path.name}': {exc}"
                ) from exc
            if progress_callback:
                progress_callback(idx, total)

        if cancel_event is not None and cancel_event.is_set():
            raise ConversionCancelledError("Conversion cancelled by user.")

        save_kwargs: dict[str, object] = {
            "resolution": float(active_layout.dpi if active_layout.page_size != "Original" else 100.0),
            "save_all": True,
        }
        if metadata is not None:
            if metadata.title.strip():
                save_kwargs["title"] = metadata.title.strip()
            if metadata.author.strip():
                save_kwargs["author"] = metadata.author.strip()
            if metadata.subject.strip():
                save_kwargs["subject"] = metadata.subject.strip()

        first, *rest = processed
        save_kwargs["append_images"] = rest
        first.save(tmp_path, "PDF", **save_kwargs)

        if not verify_pdf_output(tmp_path, expected_pages=len(processed)):
            raise ImageConversionError("Generated PDF failed post-write integrity verification.")

        tmp_path.replace(out_path)
    except (ImageConversionError, FileExistsError):
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise
    except OSError as exc:
        if tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise ImageConversionError(f"Failed to write PDF file: {exc}") from exc
    finally:
        for img in processed:
            img.close()

    return out_path
