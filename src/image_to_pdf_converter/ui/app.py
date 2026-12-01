"""Tkinter GUI for Image to PDF Converter (FrameForge — Image to PDF Studio)."""

from __future__ import annotations

import os
import platform
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageOps, ImageTk

from image_to_pdf_converter.config import (
    APP_SUBTITLE,
    APP_TITLE,
    APP_VERSION,
    AUTHOR,
    COPYRIGHT_LINE,
    GITHUB_PROFILE_URL,
    ICON_PATH,
)
from image_to_pdf_converter.core.converter import (
    ConversionCancelledError,
    ImageConversionError,
    PageLayoutOptions,
    PdfMetadata,
    collect_folder_images,
    convert_images_to_pdf,
    reorder_items,
    resolve_collision_safe_path,
    sanitize_filename,
    sort_image_paths,
    validate_image_file,
)
from image_to_pdf_converter.ui.components import ActionButton, AppHeader, CardFrame, StatusBanner
from image_to_pdf_converter.ui.theme import FONTS, PALETTE, apply_ttk_theme, center_window


def _format_file_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


class ImageToPdfApp:
    """Responsive batch Image-to-PDF desktop studio with non-blocking export and layout controls."""

    PREVIEW_SIZE = (280, 260)

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"{APP_TITLE} — {APP_SUBTITLE}")
        self.root.minsize(920, 720)
        apply_ttk_theme(self.root)
        center_window(self.root, 1000, 770)
        self._load_window_icon()

        self.image_paths: list[Path] = []
        self.output_dir_var = tk.StringVar(value=str(Path.home()))
        self.output_name_var = tk.StringVar(value="merged_images.pdf")
        self.page_size_var = tk.StringVar(value="Original")
        self.orientation_var = tk.StringVar(value="Auto")
        self.margin_mm_var = tk.StringVar(value="10")
        self.dpi_var = tk.IntVar(value=150)
        self.all_frames_var = tk.BooleanVar(value=False)
        self.meta_title_var = tk.StringVar(value="")
        self.meta_author_var = tk.StringVar(value="")

        self._preview_photo: ImageTk.PhotoImage | None = None
        self._last_saved_pdf: Path | None = None
        self._worker: threading.Thread | None = None
        self._cancel_event: threading.Event | None = None
        self._event_queue: queue.Queue[tuple[str, object]] = queue.Queue()
        self._poll_job: str | None = None

        self._build_ui()
        self._bind_shortcuts()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _load_window_icon(self) -> None:
        if ICON_PATH.is_file():
            try:
                self._icon_img = tk.PhotoImage(file=str(ICON_PATH))
                self.root.iconphoto(False, self._icon_img)
            except Exception:
                pass

    def _build_ui(self) -> None:
        container = tk.Frame(self.root, bg=PALETTE.bg)
        container.pack(fill="both", expand=True, padx=22, pady=16)

        header_row = tk.Frame(container, bg=PALETTE.bg)
        header_row.pack(fill="x", pady=(0, 12))
        AppHeader(
            header_row,
            title=APP_TITLE,
            subtitle=f"{APP_SUBTITLE} — Offline batch image ordering, page sizing, and verified atomic PDF export.",
            badge=f"v{APP_VERSION}",
        ).pack(side="left", fill="x", expand=True)
        ActionButton(header_row, "About", command=self._show_about, variant="subtle", padx=10, pady=5).pack(side="right", anchor="n")

        body = tk.Frame(container, bg=PALETTE.bg)
        body.pack(fill="both", expand=True, pady=(0, 10))

        # Left column: ordered file queue
        left_card = CardFrame(body, padding=14)
        left_card.pack(side="left", fill="both", expand=True, padx=(0, 12))

        top_left = tk.Frame(left_card.inner, bg=PALETTE.surface)
        top_left.pack(fill="x", pady=(0, 8))
        tk.Label(top_left, text="SELECTED IMAGES (PAGE ORDER • ALT+UP/DOWN)", bg=PALETTE.surface, fg=PALETTE.text_muted, font=FONTS["badge"]).pack(side="left")
        self.count_label = tk.Label(top_left, text="0 files", bg=PALETTE.surface, fg=PALETTE.accent, font=FONTS["caption"])
        self.count_label.pack(side="right")

        self.listbox = tk.Listbox(
            left_card.inner,
            bg=PALETTE.bg_secondary,
            fg=PALETTE.text,
            selectbackground=PALETTE.accent_secondary,
            selectforeground=PALETTE.text,
            font=FONTS["body"],
            relief="flat",
            bd=0,
            highlightthickness=1,
            highlightbackground=PALETTE.border,
        )
        self.listbox.pack(fill="both", expand=True, pady=(0, 10))
        self.listbox.bind("<<ListboxSelect>>", self._on_select)

        btn_row = tk.Frame(left_card.inner, bg=PALETTE.surface)
        btn_row.pack(fill="x")
        self.add_btn = ActionButton(btn_row, "Add Images", command=self._add_images, variant="primary", padx=10, pady=6)
        self.add_btn.pack(side="left", padx=(0, 5))
        ActionButton(btn_row, "Add Folder", command=self._add_folder, variant="subtle", padx=10, pady=6).pack(side="left", padx=(0, 5))
        ActionButton(btn_row, "Up", command=lambda: self._move_selected(-1), variant="subtle", padx=8, pady=6).pack(side="left", padx=(0, 4))
        ActionButton(btn_row, "Down", command=lambda: self._move_selected(1), variant="subtle", padx=8, pady=6).pack(side="left", padx=(0, 4))
        ActionButton(btn_row, "Sort A-Z", command=self._sort_by_name, variant="subtle", padx=8, pady=6).pack(side="left", padx=(0, 4))
        ActionButton(btn_row, "Remove", command=self._remove_selected, variant="subtle", padx=8, pady=6).pack(side="left", padx=(0, 4))
        ActionButton(btn_row, "Clear", command=self._clear_all, variant="danger", padx=8, pady=6).pack(side="right")

        # Right column: bounded thumbnail preview
        right_card = CardFrame(body, padding=14)
        right_card.pack(side="left", fill="y")
        tk.Label(right_card.inner, text="THUMBNAIL PREVIEW", bg=PALETTE.surface, fg=PALETTE.text_muted, font=FONTS["badge"], anchor="w").pack(fill="x", pady=(0, 8))

        self.preview_box = tk.Label(
            right_card.inner,
            text="Select an image\nto preview",
            bg=PALETTE.bg_secondary,
            fg=PALETTE.text_muted,
            font=FONTS["body"],
            width=34,
            height=14,
            relief="flat",
        )
        self.preview_box.pack(pady=(0, 8))
        self.preview_meta = tk.Label(right_card.inner, text="No image selected", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["caption"], wraplength=270, justify="left")
        self.preview_meta.pack(fill="x")

        # Page Layout & Optional Metadata card
        layout_card = CardFrame(container, padding=12)
        layout_card.pack(fill="x", pady=(0, 10))
        lrow1 = tk.Frame(layout_card.inner, bg=PALETTE.surface)
        lrow1.pack(fill="x", pady=(0, 6))

        tk.Label(lrow1, text="Page Size:", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"]).pack(side="left", padx=(0, 4))
        ttk.Combobox(lrow1, textvariable=self.page_size_var, values=("Original", "A4", "Letter"), state="readonly", width=10).pack(side="left", padx=(0, 12))

        tk.Label(lrow1, text="Orientation:", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"]).pack(side="left", padx=(0, 4))
        ttk.Combobox(lrow1, textvariable=self.orientation_var, values=("Auto", "Portrait", "Landscape"), state="readonly", width=10).pack(side="left", padx=(0, 12))

        tk.Label(lrow1, text="Margin (mm):", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"]).pack(side="left", padx=(0, 4))
        tk.Entry(lrow1, textvariable=self.margin_mm_var, width=5, bg=PALETTE.bg_secondary, fg=PALETTE.text, insertbackground=PALETTE.accent, relief="flat", justify="center").pack(side="left", padx=(0, 10), ipady=3)

        tk.Label(lrow1, text="DPI:", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"]).pack(side="left", padx=(0, 4))
        ttk.Combobox(lrow1, textvariable=self.dpi_var, values=(72, 100, 150, 200, 300), state="readonly", width=5).pack(side="left", padx=(0, 12))

        tk.Checkbutton(
            lrow1,
            text="All GIF/TIFF frames",
            variable=self.all_frames_var,
            bg=PALETTE.surface,
            fg=PALETTE.text_secondary,
            selectcolor=PALETTE.bg_secondary,
            activebackground=PALETTE.surface,
            activeforeground=PALETTE.text,
            font=FONTS["caption"],
        ).pack(side="left")

        lrow2 = tk.Frame(layout_card.inner, bg=PALETTE.surface)
        lrow2.pack(fill="x")
        tk.Label(lrow2, text="PDF Title (optional):", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["caption"]).pack(side="left", padx=(0, 4))
        tk.Entry(lrow2, textvariable=self.meta_title_var, bg=PALETTE.bg_secondary, fg=PALETTE.text, insertbackground=PALETTE.accent, relief="flat", font=FONTS["caption"], width=28).pack(side="left", padx=(0, 12), ipady=3)
        tk.Label(lrow2, text="PDF Author (optional):", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["caption"]).pack(side="left", padx=(0, 4))
        tk.Entry(lrow2, textvariable=self.meta_author_var, bg=PALETTE.bg_secondary, fg=PALETTE.text, insertbackground=PALETTE.accent, relief="flat", font=FONTS["caption"], width=24).pack(side="left", ipady=3)

        # Export settings card
        export_card = CardFrame(container, padding=12)
        export_card.pack(fill="x", pady=(0, 8))

        row1 = tk.Frame(export_card.inner, bg=PALETTE.surface)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(row1, text="Output Folder:", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"], width=14, anchor="w").pack(side="left")
        tk.Entry(row1, textvariable=self.output_dir_var, bg=PALETTE.bg_secondary, fg=PALETTE.text, insertbackground=PALETTE.accent, relief="flat", font=FONTS["body"]).pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        ActionButton(row1, "Browse...", command=self._choose_output_dir, variant="subtle", padx=12, pady=5).pack(side="left")

        row2 = tk.Frame(export_card.inner, bg=PALETTE.surface)
        row2.pack(fill="x", pady=(0, 8))
        tk.Label(row2, text="PDF Filename:", bg=PALETTE.surface, fg=PALETTE.text_secondary, font=FONTS["body_bold"], width=14, anchor="w").pack(side="left")
        tk.Entry(row2, textvariable=self.output_name_var, bg=PALETTE.bg_secondary, fg=PALETTE.text, insertbackground=PALETTE.accent, relief="flat", font=FONTS["body"]).pack(side="left", fill="x", expand=True, padx=(0, 8), ipady=5)
        self.convert_btn = ActionButton(row2, "Convert to PDF", command=self._start_convert, variant="secondary", padx=16, pady=6)
        self.convert_btn.pack(side="left", padx=(0, 6))
        self.cancel_btn = ActionButton(row2, "Cancel", command=self._cancel_convert, variant="danger", padx=12, pady=6)
        self.cancel_btn.configure(state="disabled")
        self.cancel_btn.pack(side="left", padx=(0, 6))
        self.open_folder_btn = ActionButton(row2, "Open Folder", command=self._open_output_folder, variant="subtle", padx=10, pady=6)
        self.open_folder_btn.pack(side="left")

        self.progress_bar = ttk.Progressbar(export_card.inner, maximum=100, value=0)
        self.progress_bar.pack(fill="x")

        self.status_banner = StatusBanner(container, "Add images (PNG, JPG, BMP, WEBP, TIFF, GIF) to build a raster PDF. Source files stay untouched.")
        self.status_banner.pack(fill="x")

    def _bind_shortcuts(self) -> None:
        self.listbox.bind("<Alt-Up>", lambda _e: self._move_selected(-1))
        self.listbox.bind("<Alt-Down>", lambda _e: self._move_selected(1))
        self.listbox.bind("<Delete>", lambda _e: self._remove_selected())

    def _add_images(self) -> None:
        files = filedialog.askopenfilenames(
            title="Select Images",
            filetypes=[("Image Files", "*.png *.jpg *.jpeg *.bmp *.webp *.tiff *.tif *.gif"), ("All Files", "*.*")],
        )
        if not files:
            return
        existing = {p.resolve() for p in self.image_paths}
        added = 0
        duplicates = 0
        errors: list[str] = []
        for raw in files:
            try:
                valid_path = validate_image_file(raw)
                if valid_path.resolve() in existing:
                    duplicates += 1
                    continue
                self.image_paths.append(valid_path)
                existing.add(valid_path.resolve())
                added += 1
            except ImageConversionError as exc:
                errors.append(str(exc))

        self._refresh_listbox()
        summary = f"Added {added} image(s)."
        if duplicates:
            summary += f" Skipped {duplicates} duplicate(s)."
        if errors:
            summary += f" Rejected {len(errors)} invalid file(s)."
            self.status_banner.set_status(summary, "warning")
            messagebox.showwarning("Rejected Invalid Files", "\n".join(errors[:6]))
        else:
            self.status_banner.set_status(summary, "success" if added else "info")

    def _add_folder(self) -> None:
        folder = filedialog.askdirectory(title="Select Folder of Images")
        if not folder:
            return
        candidates = collect_folder_images(folder)
        if not candidates:
            self.status_banner.set_status("No supported image files found in selected folder.", "warning")
            return
        existing = {p.resolve() for p in self.image_paths}
        added = 0
        for raw in candidates:
            try:
                valid_path = validate_image_file(raw)
                if valid_path.resolve() not in existing:
                    self.image_paths.append(valid_path)
                    existing.add(valid_path.resolve())
                    added += 1
            except ImageConversionError:
                continue
        self._refresh_listbox()
        self.status_banner.set_status(f"Added {added} image(s) from folder.", "success" if added else "info")

    def _sort_by_name(self) -> None:
        if len(self.image_paths) < 2:
            return
        self.image_paths = sort_image_paths(self.image_paths, by="name")
        self._refresh_listbox(select_index=0)
        self.status_banner.set_status("Sorted image queue alphabetically.", "info")

    def _refresh_listbox(self, select_index: int | None = None) -> None:
        self.listbox.delete(0, "end")
        total_bytes = 0
        for idx, p in enumerate(self.image_paths, start=1):
            self.listbox.insert("end", f"{idx:02d}. {p.name}")
            try:
                total_bytes += p.stat().st_size
            except OSError:
                pass
        size_txt = f" • {_format_file_size(total_bytes)}" if self.image_paths else ""
        self.count_label.configure(text=f"{len(self.image_paths)} file(s){size_txt}")
        if select_index is not None and 0 <= select_index < len(self.image_paths):
            self.listbox.selection_set(select_index)
            self._show_preview(self.image_paths[select_index])
        elif not self.image_paths:
            self._clear_preview()

    def _on_select(self, _event: tk.Event) -> None:
        sel = self.listbox.curselection()
        if sel:
            self._show_preview(self.image_paths[sel[0]])

    def _show_preview(self, path: Path) -> None:
        try:
            file_size = _format_file_size(path.stat().st_size)
            with Image.open(path) as img:
                # Bound preview memory for large JPEGs before full decode
                try:
                    img.draft("RGB", (self.PREVIEW_SIZE[0] * 2, self.PREVIEW_SIZE[1] * 2))
                except Exception:
                    pass
                img_t = ImageOps.exif_transpose(img)
                orig_w, orig_h = img_t.size
                mode = img_t.mode
                frames = getattr(img, "n_frames", 1)
                thumb = img_t.copy()
                thumb.thumbnail(self.PREVIEW_SIZE)
                self._preview_photo = ImageTk.PhotoImage(thumb)
            self.preview_box.configure(image=self._preview_photo, text="", width=self.PREVIEW_SIZE[0], height=self.PREVIEW_SIZE[1])
            frame_info = f" | Frames: {frames}" if frames > 1 else ""
            self.preview_meta.configure(text=f"{path.name}\n{orig_w} × {orig_h} px | {mode} | {file_size}{frame_info}")
        except Exception as exc:
            self._clear_preview()
            self.status_banner.set_status(f"Preview unavailable for {path.name}: {exc}", "error")

    def _clear_preview(self) -> None:
        self._preview_photo = None
        self.preview_box.configure(image="", text="Select an image\nto preview", width=34, height=14)
        self.preview_meta.configure(text="No image selected")

    def _move_selected(self, direction: int) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        updated, new_idx = reorder_items(self.image_paths, sel[0], direction)
        self.image_paths = updated
        self._refresh_listbox(select_index=new_idx)

    def _remove_selected(self) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        removed = self.image_paths.pop(idx)
        next_idx = min(idx, len(self.image_paths) - 1) if self.image_paths else None
        self._refresh_listbox(select_index=next_idx)
        self.status_banner.set_status(f"Removed {removed.name}.", "info")

    def _clear_all(self) -> None:
        if not self.image_paths:
            return
        if not messagebox.askyesno("Clear Queue", f"Remove all {len(self.image_paths)} image(s) from the queue?"):
            return
        self.image_paths.clear()
        self._refresh_listbox()
        self.progress_bar.configure(value=0)
        self.status_banner.set_status("Cleared image queue.", "info")

    def _choose_output_dir(self) -> None:
        chosen = filedialog.askdirectory(title="Select Output Folder")
        if chosen:
            self.output_dir_var.set(chosen)

    def _open_output_folder(self) -> None:
        folder = Path(self.output_dir_var.get().strip() or Path.home())
        if not folder.exists():
            self.status_banner.set_status("Output folder does not exist yet.", "warning")
            return
        try:
            system = platform.system()
            if system == "Windows":
                os.startfile(str(folder))  # type: ignore[attr-defined]
            elif system == "Darwin":
                subprocess.Popen(["open", str(folder)])
            else:
                subprocess.Popen(["xdg-open", str(folder)])
        except Exception as exc:
            self.status_banner.set_status(f"Could not open folder: {exc}", "warning")

    def _start_convert(self) -> None:
        if self._worker is not None and self._worker.is_alive():
            return
        if not self.image_paths:
            self.status_banner.set_status("Add at least one image before converting.", "error")
            return

        try:
            margin_val = float(self.margin_mm_var.get().strip() or "0")
            layout = PageLayoutOptions(
                page_size=self.page_size_var.get(),
                orientation=self.orientation_var.get(),
                margin_mm=margin_val,
                dpi=int(self.dpi_var.get()),
                include_all_frames=self.all_frames_var.get(),
            )
            layout.validate()
        except ValueError as exc:
            self.status_banner.set_status(f"Invalid layout option: {exc}", "error")
            return

        out_dir = Path(self.output_dir_var.get().strip() or Path.home())
        safe_name = sanitize_filename(self.output_name_var.get(), default_stem="merged_images")
        if not safe_name.lower().endswith(".pdf"):
            safe_name += ".pdf"
        out_path = out_dir / safe_name

        overwrite = False
        if out_path.exists():
            choice = messagebox.askyesnocancel(
                "Output File Exists",
                f"'{out_path.name}' already exists.\n\nYes: Overwrite it\nNo: Save with a unique numbered name\nCancel: Abort export",
            )
            if choice is None:
                self.status_banner.set_status("Export cancelled.", "warning")
                return
            if choice is True:
                overwrite = True
            else:
                out_path = resolve_collision_safe_path(out_path)
                self.output_name_var.set(out_path.name)

        metadata = PdfMetadata(
            title=self.meta_title_var.get().strip(),
            author=self.meta_author_var.get().strip(),
        )

        self._cancel_event = threading.Event()
        self.convert_btn.configure(state="disabled")
        self.add_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.progress_bar.configure(value=0)
        self.status_banner.set_status("Converting images to PDF...", "info")

        paths_snapshot = list(self.image_paths)

        def _worker_fn() -> None:
            try:
                def on_progress(done: int, total: int) -> None:
                    # Cap prep stage at 88%; 100% only fires after atomic write + verification
                    pct = (done / max(1, total)) * 88.0
                    self._event_queue.put(("progress", pct))

                saved = convert_images_to_pdf(
                    paths_snapshot,
                    out_path,
                    overwrite=overwrite,
                    progress_callback=on_progress,
                    layout=layout,
                    metadata=metadata,
                    cancel_event=self._cancel_event,
                )
                self._event_queue.put(("done", saved))
            except ConversionCancelledError as exc:
                self._event_queue.put(("cancelled", str(exc)))
            except (ImageConversionError, FileExistsError) as exc:
                self._event_queue.put(("error", str(exc)))

        self._worker = threading.Thread(target=_worker_fn, daemon=True)
        self._worker.start()
        self._poll_worker()

    def _cancel_convert(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
            self.status_banner.set_status("Cancelling export...", "warning")

    def _poll_worker(self) -> None:
        try:
            while True:
                kind, payload = self._event_queue.get_nowait()
                if kind == "progress":
                    self.progress_bar.configure(value=float(payload))
                elif kind == "done":
                    saved_path = Path(str(payload))
                    self._last_saved_pdf = saved_path
                    self.progress_bar.configure(value=100)
                    self._finish_worker_ui()
                    size_str = _format_file_size(saved_path.stat().st_size)
                    self.status_banner.set_status(f"Verified PDF saved ({size_str}): {saved_path.name}", "success")
                    messagebox.showinfo("Export Complete", f"Verified multi-page PDF created:\n{saved_path}")
                    return
                elif kind == "cancelled":
                    self.progress_bar.configure(value=0)
                    self._finish_worker_ui()
                    self.status_banner.set_status(str(payload), "warning")
                    return
                elif kind == "error":
                    self.progress_bar.configure(value=0)
                    self._finish_worker_ui()
                    self.status_banner.set_status(str(payload), "error")
                    messagebox.showerror("Conversion Failed", str(payload))
                    return
        except queue.Empty:
            pass
        self._poll_job = self.root.after(60, self._poll_worker)

    def _finish_worker_ui(self) -> None:
        self.convert_btn.configure(state="normal")
        self.add_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")
        self._poll_job = None

    def _show_about(self) -> None:
        messagebox.showinfo(
            f"About {APP_TITLE}",
            (
                f"{APP_TITLE} — {APP_SUBTITLE}\n"
                f"Version: {APP_VERSION}\n"
                f"Author: {AUTHOR}\n"
                f"GitHub: {GITHUB_PROFILE_URL}\n"
                f"{COPYRIGHT_LINE}\n\n"
                "Converts local images into verified raster multi-page PDFs offline using Pillow.\n"
                "Note: Embeds raster image pages (no OCR / searchable text layer)."
            ),
        )

    def _on_close(self) -> None:
        if self._cancel_event is not None:
            self._cancel_event.set()
        if self._poll_job is not None:
            try:
                self.root.after_cancel(self._poll_job)
            except Exception:
                pass
        self.root.destroy()
