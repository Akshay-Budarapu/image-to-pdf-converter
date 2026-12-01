# Troubleshooting

- **`No module named 'tkinter'`**: Install `python3-tk` on Linux or re-run Python installer with `tcl/tk` enabled on Windows/macOS.
- **`No module named 'PIL'`**: Run `pip install -r requirements.txt` inside your active virtual environment.
- **Decompression bomb error**: Extremely large images (>89.5 megapixels) are intentionally blocked to protect system memory; resize the source image first.
- **Permission denied on output folder**: Select a writable destination folder such as Documents or Desktop.
