# Contributing

1. Create a focused branch from `main`.
2. Keep `core/converter.py` free of Tkinter imports so image normalization, layout, and PDF export stay unit-testable in headless environments.
3. Add deterministic unit tests using `tmp_path` and synthetic Pillow images — never commit user photos or generated `.pdf` files.
4. Run `python scripts/test.py` (or `pytest -v`) and `ruff check .` before opening a pull request.
