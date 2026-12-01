# Architecture

- `core/converter.py`: Pure Pillow processing pipeline (`validate_image_file`, `normalize_image_for_pdf`, `fit_image_to_page`, `reorder_items`, `sanitize_filename`, `resolve_collision_safe_path`, `verify_pdf_output`, `convert_images_to_pdf`) with atomic temp-file promotion and `threading.Event` cancellation.
- `ui/app.py`, `ui/components.py`, `ui/theme.py`: Responsive Tkinter studio running exports on a background worker thread and polling a thread-safe `queue.Queue` via `root.after()`.
