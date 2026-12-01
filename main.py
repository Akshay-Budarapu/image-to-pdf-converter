"""Standalone entry point for Image to PDF Converter."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def main() -> None:
    try:
        import tkinter as tk
    except ImportError:
        print("Error: Tkinter is required to run Image to PDF Converter.")
        print("On Ubuntu/Debian Linux, install it with: sudo apt install python3-tk")
        sys.exit(1)

    try:
        import PIL  # noqa: F401
    except ImportError:
        print("Error: Pillow is required. Install it with: pip install -r requirements.txt")
        sys.exit(1)

    from image_to_pdf_converter.ui.app import ImageToPdfApp

    root = tk.Tk()
    ImageToPdfApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
