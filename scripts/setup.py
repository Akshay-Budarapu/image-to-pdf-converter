"""Environment verification script for Image to PDF Converter."""

from __future__ import annotations

import importlib.util
import platform


def main() -> int:
    print("Product        : Image to PDF Converter (FrameForge — Image to PDF Studio)")
    print(f"Python version : {platform.python_version()} (requires >= 3.11)")
    print(f"Platform       : {platform.system()} {platform.release()}")

    checks = [
        ("tkinter", "Required GUI module (Linux: sudo apt install python3-tk)"),
        ("PIL", "Required runtime dependency (pip install -r requirements.txt)"),
        ("pytest", "Optional dev test runner (pip install -r requirements-dev.txt)"),
        ("ruff", "Optional linter (pip install -r requirements-dev.txt)"),
    ]
    missing_core = 0
    for mod, desc in checks:
        found = importlib.util.find_spec(mod) is not None
        status = "OK" if found else f"MISSING ({desc})"
        print(f"  - {mod:<10}: {status}")
        if not found and mod == "PIL":
            missing_core += 1

    if missing_core:
        print("\nInstall runtime dependencies with: pip install -r requirements.txt")
        return 1
    print("\nEnvironment check complete. Launch with: python main.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
