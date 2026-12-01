# Image to PDF Converter — FrameForge Image to PDF Studio

An offline, dependable batch Image-to-PDF desktop utility built with Python 3.11+, Tkinter, and Pillow (`>=10.0.0`, MIT-CMU license).

## Key Features

- **Offline Local Processing**: Source images never leave your machine and are never modified or overwritten.
- **Broad Format & Color Mode Support**: Handles `PNG`, `JPG/JPEG`, `BMP`, `WEBP`, `TIFF/TIF`, and `GIF`, normalizing EXIF orientation, `RGBA`/`LA`/palette transparency (composited onto white RGB), Grayscale (`L`), and `CMYK`.
- **Predictable Multi-Frame Semantics**: Animated `GIF` and multi-page `TIFF` files default to **frame 0** (1 file = 1 page) for predictability, with an explicit **All GIF/TIFF frames** checkbox when multi-frame export is desired.
- **Page Layout & Optional Metadata**: Export at `Original` image dimensions or fit cleanly onto `A4` / `Letter` paper with `Auto` / `Portrait` / `Landscape` orientation, configurable margins (`0–40 mm`), and optional user-entered PDF `Title` and `Author` fields.
- **Atomic Verified Output & Cancellation**: Writes to a temporary file in the destination folder, verifies `%PDF-` header, `%%EOF` trailer, and exact page count before moving into place, and supports safe cancellation mid-batch without leaving partial PDFs.
- **Batch Studio Workflow**: Duplicate detection on add, bounded thumbnail preview with dimensions/mode/file size, keyboard reordering (`Alt+Up`, `Alt+Down`, `Delete`), Clear confirmation, collision-safe numbering option when destination exists, and Open Output Folder.

> **Important Note on PDF Content**: Pages are raster image embeddings produced by Pillow. This tool does **not** perform OCR or generate searchable text layers.

## Installation

### Prerequisites
- **Python 3.11+**
- **Pillow 10.0+** (`pip install -r requirements.txt`)
- **Tkinter**: Bundled with Windows/macOS Python installers. On Ubuntu/Debian Linux:
  ```bash
  sudo apt update && sudo apt install -y python3-tk
  ```

### Setup from Source Archive

**Windows (PowerShell):**
```powershell
Expand-Archive image-to-pdf-converter.zip -DestinationPath .
cd image-to-pdf-converter
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
python scripts/setup.py
```

**Linux / macOS:**
```bash
unzip image-to-pdf-converter.zip
cd image-to-pdf-converter
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python scripts/setup.py
```

## Running the Application

```bash
python main.py
```

### Keyboard Shortcuts (when file queue is focused)
- `Alt+Up` / `Alt+Down` — Move selected image earlier/later in page order
- `Delete` — Remove selected image from queue

## Running Tests & Quality Checks

```bash
# Run full test suite (works with pytest or stdlib fallback)
python scripts/test.py

# Directly with pytest (when installed)
pytest -v

# Linting with Ruff (when installed)
ruff check .

# Build clean reproducible distribution archive
python scripts/package.py
```

## Screenshots

Screenshots are **not yet captured** (the packaging environment is headless without Tkinter). See [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md) for the local capture checklist.

## Third-Party Dependencies & Licenses
- **Pillow** (`>=10.0.0`): Licensed under the MIT-CMU License.

## License

MIT License — see [LICENSE](LICENSE).

## Author

**Akshay Budarapu**
- GitHub: [https://github.com/Akshay-Budarapu](https://github.com/Akshay-Budarapu)
- Copyright (c) 2026 Akshay Budarapu
