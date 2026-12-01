# Security & Privacy Policy

## Security and Privacy Design
- **100% Offline Processing**: Selected images are processed strictly locally with Pillow; no files or metadata are uploaded or transmitted.
- **Untrusted Input Hardening**: Files are validated for existence, regular-file type, non-zero size, supported extension, and Pillow structural integrity (`Image.verify()`). Pillow's `MAX_IMAGE_PIXELS` decompression-bomb protection remains deliberately enabled and is never disabled globally.
- **Safe Output & Source Immutability**: Source images are never modified or overwritten. PDFs are written atomically to a temporary file in the destination folder, verified (`%PDF-`, `%%EOF`, exact page count), and only then moved into place. Failed or cancelled exports clean up only their own temporary file.
- **Windows-Safe Filenames**: `sanitize_filename()` strips control characters and path separators, caps filename length, and neutralizes reserved Windows device stems (`CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9`, `LPT1`–`LPT9`).
- **Explicit Metadata Only**: Optional PDF Title and Author fields are populated only when explicitly entered by the user.

## Reporting a Vulnerability
1. Do not post public exploit details in a public issue.
2. Report the issue privately to the maintainer (**Akshay Budarapu**, GitHub: `Akshay-Budarapu`, https://github.com/Akshay-Budarapu).
