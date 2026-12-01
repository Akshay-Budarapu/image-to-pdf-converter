"""Styled, keyboard-accessible Tkinter UI components for Image to PDF Converter."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable

from image_to_pdf_converter.ui.theme import FONTS, PALETTE


class CardFrame(tk.Frame):
    """Elevated surface container with a subtle border."""

    def __init__(self, master: tk.Misc, padding: int = 16, **kwargs) -> None:
        super().__init__(
            master,
            bg=PALETTE.surface,
            highlightbackground=PALETTE.border,
            highlightthickness=1,
            bd=0,
            **kwargs,
        )
        self.inner = tk.Frame(self, bg=PALETTE.surface)
        self.inner.pack(fill="both", expand=True, padx=padding, pady=padding)


class ActionButton(tk.Button):
    """Flat, hover- and focus-aware button in primary, secondary, subtle, danger, or success variants."""

    VARIANTS = {
        "primary": (PALETTE.accent, PALETTE.accent_hover, PALETTE.button_text),
        "secondary": (PALETTE.accent_secondary, PALETTE.accent_secondary_hover, PALETTE.text),
        "subtle": (PALETTE.bg_secondary, PALETTE.surface_hover, PALETTE.text),
        "danger": (PALETTE.error, "#E98686", PALETTE.button_text),
        "success": (PALETTE.success, "#6EC99D", PALETTE.button_text),
    }

    def __init__(
        self,
        master: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        variant: str = "primary",
        padx: int = 16,
        pady: int = 8,
        **kwargs,
    ) -> None:
        bg, hover_bg, fg = self.VARIANTS.get(variant, self.VARIANTS["primary"])
        self._bg = bg
        self._hover_bg = hover_bg
        super().__init__(
            master,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=hover_bg,
            activeforeground=fg,
            disabledforeground=PALETTE.text_muted,
            font=FONTS["body_bold"],
            relief="flat",
            bd=0,
            padx=padx,
            pady=pady,
            cursor="hand2",
            takefocus=1,
            highlightthickness=2,
            highlightbackground=PALETTE.surface,
            highlightcolor=PALETTE.accent,
            **kwargs,
        )
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    def _on_enter(self, _event: tk.Event) -> None:
        if str(self.cget("state")) != "disabled":
            self.configure(bg=self._hover_bg)

    def _on_leave(self, _event: tk.Event) -> None:
        self.configure(bg=self._bg)


class StatusBanner(tk.Frame):
    """Inline notification bar for info, success, warning, and error messages."""

    COLORS = {
        "info": PALETTE.accent_secondary,
        "success": PALETTE.success,
        "warning": PALETTE.warning,
        "error": PALETTE.error,
    }

    def __init__(self, master: tk.Misc, initial_text: str = "") -> None:
        super().__init__(
            master,
            bg=PALETTE.bg_secondary,
            highlightbackground=PALETTE.border,
            highlightthickness=1,
        )
        self._indicator = tk.Frame(self, bg=PALETTE.accent_secondary, width=4)
        self._indicator.pack(side="left", fill="y")
        self._label = tk.Label(
            self,
            text=initial_text,
            bg=PALETTE.bg_secondary,
            fg=PALETTE.text_secondary,
            font=FONTS["caption"],
            anchor="w",
            padx=10,
            pady=6,
        )
        self._label.pack(side="left", fill="x", expand=True)

    def set_status(self, message: str, level: str = "info") -> None:
        color = self.COLORS.get(level, PALETTE.accent_secondary)
        self._indicator.configure(bg=color)
        fg = PALETTE.text if level in ("success", "warning", "error") else PALETTE.text_secondary
        self._label.configure(text=message, fg=fg)


class AppHeader(tk.Frame):
    """Application header with title, subtitle, and optional badge."""

    def __init__(
        self,
        master: tk.Misc,
        title: str,
        subtitle: str,
        badge: str | None = None,
    ) -> None:
        super().__init__(master, bg=PALETTE.bg)
        top_row = tk.Frame(self, bg=PALETTE.bg)
        top_row.pack(fill="x")

        tk.Label(
            top_row,
            text=title,
            bg=PALETTE.bg,
            fg=PALETTE.text,
            font=FONTS["title"],
            anchor="w",
        ).pack(side="left")

        if badge:
            tk.Label(
                top_row,
                text=badge,
                bg=PALETTE.surface,
                fg=PALETTE.accent,
                font=FONTS["badge"],
                padx=8,
                pady=3,
            ).pack(side="right", pady=4)

        tk.Label(
            self,
            text=subtitle,
            bg=PALETTE.bg,
            fg=PALETTE.text_secondary,
            font=FONTS["subtitle"],
            anchor="w",
            wraplength=860,
            justify="left",
        ).pack(fill="x", pady=(4, 0))
