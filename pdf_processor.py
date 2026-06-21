import base64
import io
import os
from pdf2image import convert_from_path
from PIL import Image as PILImage

# ── Size controls ──────────────────────────────────────────────────────────
# Anthropic's hard limit is ~20MB per request (all images combined).
# JPEG at quality=70 is ~10x smaller than PNG for the same resolution.
# At DPI=100 a typical A4 page is ~827×1169px — plenty for Claude to read.
MAX_PAGES   = 10          # never send more than this many pages per document
DPI_DEFAULT = 100         # low enough to stay well under the size limit
MAX_WIDTH   = 1024        # resize wider pages down to this (preserves aspect)
JPEG_QUALITY = 72         # 70-75 is the sweet spot: readable + compact


def encode_image_to_base64(image: PILImage.Image) -> str:
    """
    Converts a PIL Image to a base64 JPEG string.
    JPEG is used instead of PNG — typically 5-10x smaller for the same DPI,
    which is the primary fix for the 413 Request Too Large error.
    """
    # Convert RGBA/P modes (common in PDFs) to RGB before JPEG encoding
    if image.mode in ("RGBA", "P", "LA"):
        image = image.convert("RGB")

    # Resize if wider than MAX_WIDTH (keeps aspect ratio)
    if image.width > MAX_WIDTH:
        ratio  = MAX_WIDTH / image.width
        new_h  = int(image.height * ratio)
        image  = image.resize((MAX_WIDTH, new_h), PILImage.LANCZOS)

    buffered = io.BytesIO()
    image.save(buffered, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


def process_pdf_for_vision(pdf_path: str, doc_type: str, dpi: int = DPI_DEFAULT) -> list:
    """
    Converts a PDF into a list of content blocks for the Anthropic multimodal API.
    Each page becomes TWO blocks:
      1. A text label  → [Document reference: thermal_page_N]
      2. A JPEG image  → base64-encoded, resized, quality-compressed

    Pages beyond MAX_PAGES are skipped with a warning (avoids 413 errors on
    large thermal PDFs).

    Args:
        pdf_path:  Absolute path to the PDF file.
        doc_type:  'inspection' or 'thermal' — used to build the page label.
        dpi:       Render resolution. 100 DPI is sufficient for Claude vision.

    Returns:
        A flat list of Anthropic content blocks ready for messages[].
    """
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    try:
        pages = convert_from_path(pdf_path, dpi=dpi)
    except Exception as e:
        print(f"[pdf_processor] Error converting {pdf_path}: {e}")
        print("  Ensure Poppler is installed (see requirements.txt for instructions).")
        return []

    if len(pages) > MAX_PAGES:
        print(
            f"[pdf_processor] {doc_type} PDF has {len(pages)} pages — "
            f"capping at {MAX_PAGES} to stay within API size limits."
        )
        pages = pages[:MAX_PAGES]

    vision_payload = []

    for i, page in enumerate(pages):
        page_label = f"{doc_type}_page_{i + 1}"

        # Block 1: text label — Claude uses this to cite thermal_image_reference
        vision_payload.append({
            "type": "text",
            "text": f"[Document reference: {page_label}]"
        })

        # Block 2: compressed JPEG image
        vision_payload.append({
            "type": "image",
            "source": {
                "type": "base64",
                "media_type": "image/jpeg",
                "data": encode_image_to_base64(page),
            },
        })

    return vision_payload


def save_page_as_image(pdf_path: str, page_number: int, output_path: str) -> bool:
    """
    Saves a single PDF page as a PNG file for inline placement in the DDR PDF.

    Args:
        pdf_path:    Path to the source PDF.
        page_number: 1-indexed page number to extract.
        output_path: Where to save the PNG.

    Returns:
        True on success, False on failure.
    """
    try:
        pages = convert_from_path(
            pdf_path, dpi=250, first_page=page_number, last_page=page_number
        )
        if pages:
            pages[0].save(output_path, "PNG")
            return True
        return False
    except Exception as e:
        print(f"[pdf_processor] Failed to save page {page_number} as image: {e}")
        return False