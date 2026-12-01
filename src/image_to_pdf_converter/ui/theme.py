"""Local design system and color tokens for Image to PDF Converter."""

from __future__ import annotations

import platform
from dataclasses import dataclass


@dataclass(frozen=True)
class ThemePalette:
    """Color palette tokens for Image to PDF Converter."""

    bg: str = "#101318"
    bg_secondary: str = "#171C23"
    surface: str = "#202630"
    surface_hover: str = "#29313E"
    border: str = "#323C4C"
    accent: str = "#D48B5C"
    accent_hover: str = "#E29D70"
    accent_secondary: str = "#6A8CAF"
    accent_secondary_hover: str = "#7E9FC0"
    text: str = "#F1F1F2"
    text_secondary: str = "#A5ABB5"
    text_muted: str = "#78808C"
    success: str = "#58B88A"
    warning: str = "#E0B25B"
    error: str = "#DF7070"
    button_text: str = "#101216"


PALETTE = ThemePalette()


def get_font_family() -> str:
    """Return a clean sans-serif font available on the current platform."""
    system = platform.system()
    if system == "Windows":
        return "Segoe UI"
    if system == "Darwin":
        return "SF Pro Text"
    return "DejaVu Sans"


def get_mono_family() -> str:
    """Return a clean monospace font available on the current platform."""
    system = platform.system()
    if system == "Windows":
        return "Consolas"
    if system == "Darwin":
        return "Menlo"
    return "DejaVu Sans Mono"


FONTS: dict[str, tuple[str, int, str]] = {
    "title": (get_font_family(), 20, "bold"),
    "subtitle": (get_font_family(), 11, "normal"),
    "heading": (get_font_family(), 14, "bold"),
    "subheading": (get_font_family(), 12, "bold"),
    "body": (get_font_family(), 10, "normal"),
    "body_bold": (get_font_family(), 10, "bold"),
    "caption": (get_font_family(), 9, "normal"),
    "badge": (get_font_family(), 8, "bold"),
    "mono": (get_mono_family(), 11, "normal"),
    "mono_lg": (get_mono_family(), 16, "bold"),
    "display": (get_mono_family(), 42, "bold"),
}


def center_window(window, width: int, height: int) -> None:
    """Center a Tkinter window on the primary display."""
    window.update_idletasks()
    screen_w = window.winfo_screenwidth()
    screen_h = window.winfo_screenheight()
    x = max(0, (screen_w - width) // 2)
    y = max(0, (screen_h - height) // 2)
    window.geometry(f"{width}x{height}+{x}+{y}")


def apply_ttk_theme(root) -> None:
    """Configure ttk styles to match the product design palette."""
    from tkinter import ttk

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    root.configure(bg=PALETTE.bg)
    style.configure(".", background=PALETTE.bg, foreground=PALETTE.text, font=FONTS["body"])
    style.configure("TFrame", background=PALETTE.bg)
    style.configure("Secondary.TFrame", background=PALETTE.bg_secondary)
    style.configure("Card.TFrame", background=PALETTE.surface)
    style.configure("TLabel", background=PALETTE.bg, foreground=PALETTE.text, font=FONTS["body"])
    style.configure(
        "TCombobox",
        fieldbackground=PALETTE.bg_secondary,
        background=PALETTE.surface,
        foreground=PALETTE.text,
        arrowcolor=PALETTE.accent,
        bordercolor=PALETTE.border,
        lightcolor=PALETTE.border,
        darkcolor=PALETTE.border,
    )
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", PALETTE.bg_secondary)],
        selectbackground=[("readonly", PALETTE.surface_hover)],
        selectforeground=[("readonly", PALETTE.text)],
    )
    style.configure(
        "TProgressbar",
        troughcolor=PALETTE.bg_secondary,
        background=PALETTE.accent,
        bordercolor=PALETTE.border,
        lightcolor=PALETTE.accent,
        darkcolor=PALETTE.accent,
        thickness=10,
    )
    style.configure(
        "Treeview",
        background=PALETTE.bg_secondary,
        fieldbackground=PALETTE.bg_secondary,
        foreground=PALETTE.text,
        bordercolor=PALETTE.border,
        rowheight=28,
        font=FONTS["body"],
    )
    style.configure(
        "Treeview.Heading",
        background=PALETTE.surface,
        foreground=PALETTE.accent,
        font=FONTS["body_bold"],
        relief="flat",
    )
    style.map(
        "Treeview",
        background=[("selected", PALETTE.surface_hover)],
        foreground=[("selected", PALETTE.text)],
    )
