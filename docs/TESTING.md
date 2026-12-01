# Testing Guide

Run all 6 unit/integration test groups:
```bash
python scripts/test.py
# or with pytest:
pytest -v
```

## Manual GUI Verification Checklist
1. Launch `python main.py` with Tkinter and Pillow installed.
2. Add mixed PNG (transparent), JPEG (EXIF-rotated), and GIF files; verify duplicate skipping and invalid-file rejection.
3. Reorder pages with buttons and `Alt+Up`/`Alt+Down`/`Delete`; verify thumbnail preview updates cleanly.
4. Test `A4` Portrait with `10 mm` margin, overwrite/collision-safe numbering prompt, Cancel during a large batch, and Open Output Folder.
