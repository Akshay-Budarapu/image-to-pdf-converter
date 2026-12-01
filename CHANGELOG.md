# Changelog

All notable changes to **Image to PDF Converter (FrameForge — Image to PDF Studio)** are documented here.

## [1.1.0] - 2026-12-01

### Added
- **Atomic Verified PDF Export (`core/converter.py`)**: Writes to a temporary `.tmp_*.pdf` file in the destination directory, runs `verify_pdf_output(expected_pages=...)`, and atomically promotes to the final destination only after verification passes.
- **Page Layout & Optional Metadata (`PageLayoutOptions`, `PdfMetadata`)**: Supports `Original`, `A4`, and `Letter` paper sizes; `Auto`, `Portrait`, and `Landscape` orientation; configurable margins (`0–40 mm`); explicit opt-in all-frame extraction for animated GIF / multi-page TIFF (frame 0 remains default); and optional user-supplied PDF Title/Author/Subject.
- **File Safety Hardening**: Deliberate Pillow decompression-bomb guard, empty-file & directory checks, source-overwrite guard, Windows reserved filename sanitization (`CON`, `NUL`, `COM1`–`LPT9`), `resolve_collision_safe_path()`, and `ConversionCancelledError` cleanup.
- **Non-Blocking Studio UI (`ui/app.py`, `ui/components.py`)**: Background worker thread + Cancel button, progress capped at 88% until post-write verification succeeds, duplicate-file detection, Clear queue confirmation, Open Output Folder button, bounded preview (`Image.draft` + file size/frame info), keyboard shortcuts (`Alt+Up`, `Alt+Down`, `Delete`), visible focus rings, and About dialog.
- **Expanded Tests & CI**: Added tests for EXIF rotation, RGBA/LA/Palette/Grayscale/CMYK, animated GIF frames, A4/Letter layouts, Windows reserved names, cancellation cleanup, and 10-image batches, plus `.github/workflows/ci.yml`.

### Fixed
- Corrected all repository copyright, metadata, and documentation attribution to **Akshay Budarapu** (`Akshay-Budarapu`).
- Updated `scripts/package.py` to exclude generated `.pdf` files, `.tmp`/`.bak` files, and coverage artifacts.

## [1.0.0] - 2026-11-30
- Initial standalone Image to PDF Converter release with multi-image selection, thumbnail preview, reordering, EXIF/alpha normalization, and overwrite protection.
