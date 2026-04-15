"""
Image processor service.
Handles validation (type, size, dimensions) and lightweight preprocessing
before the image is forwarded to the Claude AI model.
"""

import io
import logging
from typing import Optional

from fastapi import UploadFile
from PIL import Image

from litterae_ai.config import get_settings
from litterae_ai.utils.errors import (
    FileTooLargeError,
    ImageDimensionError,
    InvalidImageError,
    UnsupportedMediaTypeError,
)

logger = logging.getLogger(__name__)

# Map MIME types to PIL format identifiers used during re-encoding
_MIME_TO_PIL_FORMAT: dict[str, str] = {
    "image/jpeg": "JPEG",
    "image/png": "PNG",
    "image/tiff": "TIFF",
    "image/webp": "WEBP",
}


async def validate_and_preprocess(
    file: UploadFile,
) -> tuple[bytes, str]:
    """
    Validate an uploaded image file and return its raw bytes together with its
    detected MIME type.

    Steps:
      1. Check MIME type against the allow-list.
      2. Read all bytes and enforce the file-size limit.
      3. Decode the image with Pillow to verify it is a genuine image.
      4. Check image dimensions.
      5. Re-encode to a normalised format (JPEG for photos, PNG for graphics).

    Returns:
        (image_bytes, mime_type) – the (possibly re-encoded) image bytes and its
        MIME type string.

    Raises:
        UnsupportedMediaTypeError: The content-type is not in the allow-list.
        FileTooLargeError:         The file exceeds the size limit.
        InvalidImageError:         Pillow cannot decode the file as an image.
        ImageDimensionError:       The image is wider or taller than the limit.
    """
    settings = get_settings()

    # 1. MIME-type check
    content_type: str = file.content_type or ""
    if content_type not in settings.allowed_image_types:
        raise UnsupportedMediaTypeError(
            media_type=content_type,
            allowed=settings.allowed_image_types,
        )

    # 2. Read bytes and enforce size limit
    raw_bytes: bytes = await file.read()
    if len(raw_bytes) > settings.max_file_size_bytes:
        raise FileTooLargeError(
            size_bytes=len(raw_bytes),
            max_bytes=settings.max_file_size_bytes,
        )

    # 3. Decode with Pillow
    try:
        image: Image.Image = Image.open(io.BytesIO(raw_bytes))
        image.verify()  # Verify the image header without fully loading it
        # Re-open after verify (Pillow closes the file after verify)
        image = Image.open(io.BytesIO(raw_bytes))
    except Exception as exc:
        logger.warning("Failed to decode uploaded image: %s", exc)
        raise InvalidImageError() from exc

    # 4. Dimension check
    width, height = image.size
    if width > settings.max_image_width or height > settings.max_image_height:
        raise ImageDimensionError(
            width=width,
            height=height,
            max_w=settings.max_image_width,
            max_h=settings.max_image_height,
        )

    # 5. Re-encode to normalised format
    #    Convert palette/transparency modes to RGB before JPEG encoding.
    output_bytes, output_mime = _reencode_image(image, content_type)

    logger.info(
        "Image validated – dimensions: %dx%d, size: %.2f KB, mime: %s",
        width,
        height,
        len(output_bytes) / 1024,
        output_mime,
    )
    return output_bytes, output_mime


def get_image_dimensions(image_bytes: bytes) -> Optional[str]:
    """
    Return a 'WIDTHxHEIGHT' string for the given image bytes, or None on error.
    Used to populate the metadata field in the response.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        return f"{img.width}x{img.height}"
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _reencode_image(image: Image.Image, original_mime: str) -> tuple[bytes, str]:
    """
    Re-encode a Pillow image to a stable format suitable for API submission.

    - TIFF and WebP images are converted to PNG to maximise compatibility.
    - JPEG images stay as JPEG.
    - PNG images stay as PNG.

    Returns:
        (bytes, mime_type)
    """
    buf = io.BytesIO()

    if original_mime == "image/jpeg":
        # Ensure the image is in a JPEG-compatible mode
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
        image.save(buf, format="JPEG", quality=95)
        return buf.getvalue(), "image/jpeg"
    else:
        # PNG is the safe universal fallback for non-JPEG sources
        if image.mode not in ("RGB", "RGBA", "L", "LA"):
            image = image.convert("RGBA")
        image.save(buf, format="PNG")
        return buf.getvalue(), "image/png"
