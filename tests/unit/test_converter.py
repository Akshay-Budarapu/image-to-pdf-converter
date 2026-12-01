"""Comprehensive deterministic unit and integration tests for Image to PDF Converter."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest

from image_to_pdf_converter.config import ICON_PATH, MAX_FILENAME_LENGTH
from image_to_pdf_converter.core.converter import (
    ConversionCancelledError,
    ImageConversionError,
    PageLayoutOptions,
    PdfMetadata,
    collect_folder_images,
    convert_images_to_pdf,
    fit_image_to_page,
    normalize_image_for_pdf,
    reorder_items,
    resolve_collision_safe_path,
    sanitize_filename,
    sort_image_paths,
    validate_image_file,
    verify_pdf_output,
)


def test_validation_rejects_missing_dir_empty_corrupt_and_unsupported(tmp_path: Path) -> None:
    pytest.importorskip("PIL.Image")
    missing = tmp_path / "missing.png"
    subdir = tmp_path / "folder.png"
    subdir.mkdir()
    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hello", encoding="utf-8")
    mislabeled = tmp_path / "fake.jpg"
    mislabeled.write_text("this is not a jpeg", encoding="utf-8")

    for candidate in (missing, subdir, empty, bad_ext, mislabeled):
        raised = False
        try:
            validate_image_file(candidate)
        except ImageConversionError:
            raised = True
        assert raised, f"Expected ImageConversionError for {candidate.name}"


def test_color_modes_exif_orientation_and_animated_gif_frames(tmp_path: Path) -> None:
    Image = pytest.importorskip("PIL.Image")
    # 1. EXIF orientation tag 274 = 6 (rotate 90 deg CW: 120x60 -> 60x120)
    exif_jpg = tmp_path / "rotated.jpg"
    base_img = Image.new("RGB", (120, 60), (200, 100, 50))
    exif = base_img.getexif()
    exif[274] = 6
    base_img.save(exif_jpg, exif=exif)
    with Image.open(exif_jpg) as opened:
        norm = normalize_image_for_pdf(opened)
        assert norm.size == (60, 120)
        assert norm.mode == "RGB"
        norm.close()

    # 2. RGBA, LA, Palette with transparency, Grayscale, CMYK
    rgba_p = tmp_path / "rgba.png"
    la_p = tmp_path / "la.png"
    pal_p = tmp_path / "pal.png"
    gray_p = tmp_path / "gray.bmp"
    cmyk_p = tmp_path / "cmyk.jpg"

    Image.new("RGBA", (80, 60), (197, 138, 98, 128)).save(rgba_p)
    Image.new("LA", (80, 60), (120, 180)).save(la_p)
    p_img = Image.new("P", (80, 60), 1)
    p_img.info["transparency"] = 0
    p_img.save(pal_p, transparency=0)
    Image.new("L", (80, 60), 160).save(gray_p)
    Image.new("CMYK", (80, 60), (10, 40, 80, 0)).save(cmyk_p)

    orig_bytes = rgba_p.read_bytes()
    out_pdf = tmp_path / "modes_test"
    saved = convert_images_to_pdf(
        [exif_jpg, rgba_p, la_p, pal_p, gray_p, cmyk_p],
        out_pdf,
        metadata=PdfMetadata(title="Color Modes Check", author="QA"),
    )
    assert saved == tmp_path / "modes_test.pdf"
    assert verify_pdf_output(saved, expected_pages=6) is True
    assert rgba_p.read_bytes() == orig_bytes  # source untouched

    # 3. Animated GIF: default first frame (1 page) vs opt-in all frames (3 pages)
    gif_path = tmp_path / "anim.gif"
    frames = [
        Image.new("RGB", (60, 60), (200, 50, 50)),
        Image.new("RGB", (60, 60), (50, 200, 50)),
        Image.new("RGB", (60, 60), (50, 50, 200)),
    ]
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=100, loop=0)

    pdf_single = convert_images_to_pdf([gif_path], tmp_path / "gif_single.pdf")
    assert verify_pdf_output(pdf_single, expected_pages=1) is True

    pdf_all = convert_images_to_pdf(
        [gif_path],
        tmp_path / "gif_all.pdf",
        layout=PageLayoutOptions(include_all_frames=True),
    )
    assert verify_pdf_output(pdf_all, expected_pages=3) is True


def test_page_layout_a4_letter_orientations_and_validation(tmp_path: Path) -> None:
    Image = pytest.importorskip("PIL.Image")
    wide = Image.new("RGB", (300, 100), (100, 150, 200))
    a4_auto = fit_image_to_page(wide, PageLayoutOptions(page_size="A4", orientation="Auto", margin_mm=10, dpi=100))
    assert a4_auto.width > a4_auto.height  # Auto picks Landscape for wide image
    a4_auto.close()

    letter_port = fit_image_to_page(wide, PageLayoutOptions(page_size="Letter", orientation="Portrait", margin_mm=15, dpi=100))
    assert letter_port.height > letter_port.width
    letter_port.close()
    wide.close()

    # Invalid layout options rejected
    for bad in (
        PageLayoutOptions(page_size="B5"),
        PageLayoutOptions(orientation="Diagonal"),
        PageLayoutOptions(margin_mm=-1),
        PageLayoutOptions(margin_mm=50),
        PageLayoutOptions(dpi=50),
    ):
        raised = False
        try:
            bad.validate()
        except ValueError:
            raised = True
        assert raised

    img = tmp_path / "sample.png"
    Image.new("RGB", (200, 120), (88, 184, 138)).save(img)
    out = convert_images_to_pdf(
        [img],
        tmp_path / "a4_out.pdf",
        layout=PageLayoutOptions(page_size="A4", orientation="Portrait", margin_mm=10, dpi=100),
    )
    assert verify_pdf_output(out, expected_pages=1) is True


def test_overwrite_collision_safe_and_cancellation_cleanup(tmp_path: Path) -> None:
    Image = pytest.importorskip("PIL.Image")
    img1 = tmp_path / "p1.png"
    img2 = tmp_path / "p2.png"
    Image.new("RGB", (64, 64), (16, 18, 22)).save(img1)
    Image.new("RGB", (64, 64), (197, 138, 98)).save(img2)

    out_pdf = tmp_path / "exists.pdf"
    convert_images_to_pdf([img1], out_pdf)
    original_pdf_bytes = out_pdf.read_bytes()

    # Overwrite=False raises without modifying existing PDF
    raised = False
    try:
        convert_images_to_pdf([img1], out_pdf, overwrite=False)
    except FileExistsError:
        raised = True
    assert raised
    assert out_pdf.read_bytes() == original_pdf_bytes

    # Collision-safe naming produces exists_1.pdf
    safe_next = resolve_collision_safe_path(out_pdf)
    assert safe_next == tmp_path / "exists_1.pdf"

    # Cancellation leaves no partial PDF and no temp files
    cancel_ev = threading.Event()
    cancel_ev.set()
    cancelled_out = tmp_path / "cancelled.pdf"
    raised_cancel = False
    try:
        convert_images_to_pdf([img1, img2], cancelled_out, cancel_event=cancel_ev)
    except ConversionCancelledError:
        raised_cancel = True
    assert raised_cancel
    assert not cancelled_out.exists()
    assert list(tmp_path.glob(".tmp_*.pdf")) == []


def test_reorder_and_windows_safe_filename_sanitization() -> None:
    orig = [Path("a.png"), Path("b.png"), Path("c.png")]
    moved, idx = reorder_items(orig, 1, -1)
    assert moved == [Path("b.png"), Path("a.png"), Path("c.png")]
    assert idx == 0
    assert orig == [Path("a.png"), Path("b.png"), Path("c.png")]  # input unchanged

    unchanged, idx2 = reorder_items(moved, 0, -1)
    assert unchanged == moved and idx2 == 0
    unchanged2, idx3 = reorder_items(moved, 99, 1)
    assert unchanged2 == moved and idx3 == 99

    assert sanitize_filename("report:2026/final*.pdf") == "report2026final.pdf"
    assert sanitize_filename("CON.pdf") == "CON_file.pdf"
    assert sanitize_filename("nul") == "nul_file"
    assert sanitize_filename("   ...  ", default_stem="merged") == "merged"
    assert sanitize_filename("résumé_2026.pdf") == "résumé_2026.pdf"
    long_clean = sanitize_filename("a" * 300 + ".pdf")
    assert len(long_clean) <= MAX_FILENAME_LENGTH and long_clean.endswith(".pdf")
    assert ICON_PATH.is_file()


def test_bounded_multi_image_batch(tmp_path: Path) -> None:
    Image = pytest.importorskip("PIL.Image")
    paths = []
    for i in range(10):
        p = tmp_path / f"batch_{i:02d}.png"
        Image.new("RGB", (100 + i * 10, 80 + i * 5), (i * 20, 120, 200 - i * 15)).save(p)
        paths.append(p)
    out = convert_images_to_pdf(paths, tmp_path / "batch_10.pdf")
    assert verify_pdf_output(out, expected_pages=10) is True


def test_sort_collect_folder_and_layout_validation(tmp_path: Path) -> None:
    (tmp_path / "b.png").write_bytes(b"12345")
    (tmp_path / "a.jpg").write_bytes(b"12")
    (tmp_path / "notes.txt").write_text("ignore", encoding="utf-8")

    collected = collect_folder_images(tmp_path)
    assert [p.name for p in collected] == ["a.jpg", "b.png"]
    by_size = sort_image_paths(collected, by="size", reverse=True)
    assert [p.name for p in by_size] == ["b.png", "a.jpg"]

    PageLayoutOptions(page_size="A4", orientation="Portrait", margin_mm=10, dpi=300).validate()
    for bad in (
        PageLayoutOptions(page_size="B5"),
        PageLayoutOptions(dpi=50),
        PageLayoutOptions(margin_mm=45),
    ):
        raised = False
        try:
            bad.validate()
        except ValueError:
            raised = True
        assert raised
