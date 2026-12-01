"""Automated test runner for Image to PDF Converter (supports pytest and stdlib unittest fallback)."""

from __future__ import annotations

import importlib.util
import inspect
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"


def _run_pytest() -> int:
    return subprocess.call([sys.executable, "-m", "pytest", "-v"], cwd=str(REPO_ROOT))


def _run_fallback() -> int:
    for p in (str(REPO_ROOT), str(SRC_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)

    test_files = sorted((REPO_ROOT / "tests").rglob("test_*.py"))
    passed = 0
    failed = 0
    skipped = 0

    for tf in test_files:
        spec = importlib.util.spec_from_file_location(f"_t_{tf.stem}", tf)
        assert spec and spec.loader
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod
        spec.loader.exec_module(mod)

        for name, fn in inspect.getmembers(mod, inspect.isfunction):
            if not name.startswith("test_"):
                continue
            sig = inspect.signature(fn)
            try:
                if "tmp_path" in sig.parameters:
                    with tempfile.TemporaryDirectory() as td:
                        fn(Path(td))
                else:
                    fn()
                passed += 1
                print(f"PASS  {tf.relative_to(REPO_ROOT)}::{name}")
            except unittest_skip_exceptions() as exc:
                skipped += 1
                print(f"SKIP  {tf.relative_to(REPO_ROOT)}::{name} ({exc})")
            except Exception:
                failed += 1
                print(f"FAIL  {tf.relative_to(REPO_ROOT)}::{name}")
                traceback.print_exc()

    print(f"\nResults: {passed} passed, {failed} failed, {skipped} skipped ({len(test_files)} files).")
    return 0 if failed == 0 else 1


def unittest_skip_exceptions():
    import unittest
    excs = [unittest.SkipTest]
    return tuple(excs)


def main() -> int:
    if importlib.util.find_spec("pytest") is not None:
        return _run_pytest()
    print("pytest not installed; executing standalone test runner...\n")
    return _run_fallback()


if __name__ == "__main__":
    raise SystemExit(main())
