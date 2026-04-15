"""
Transcription route – POST /api/v1/transcribe

Accepts a manuscript image (multipart/form-data) with an optional JSON context
field, validates the image, and returns a structured AI-powered transcription.
"""

import json
import logging
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile, status
from fastapi.responses import JSONResponse

from litterae_ai.models.request import TranscriptionContext
from litterae_ai.models.response import TranscribeResponse
from litterae_ai.services.image_processor import get_image_dimensions, validate_and_preprocess
from litterae_ai.services.transcription import transcribe_image

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post(
    "/transcribe",
    response_model=TranscribeResponse,
    status_code=status.HTTP_200_OK,
    summary="Transcribe a manuscript image",
    description=(
        "Upload a manuscript image (JPEG, PNG, TIFF, or WebP) and receive a "
        "palaeographically faithful transcription produced by Claude AI, including "
        "line-by-line segments with confidence scores and processing metadata."
    ),
)
async def transcribe(
    image: UploadFile = File(
        ...,
        description="Manuscript image file (JPEG, PNG, TIFF, or WebP; max 20 MB).",
    ),
    context: Optional[str] = Form(
        default=None,
        description=(
            "Optional JSON string with contextual hints: "
            '{"language": "Latin", "dateEstimate": "13th century", "region": "France"}'
        ),
    ),
) -> TranscribeResponse:
    """
    POST /api/v1/transcribe

    Process flow:
      1. Parse optional context JSON.
      2. Validate and pre-process the uploaded image.
      3. Send the image to Claude for palaeographic transcription.
      4. Return the structured response.
    """
    # 1. Parse the optional context field
    parsed_context: Optional[TranscriptionContext] = None
    if context:
        try:
            context_dict = json.loads(context)
            parsed_context = TranscriptionContext(**context_dict)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Invalid context JSON: %s", exc)
            return JSONResponse(
                status_code=status.HTTP_400_BAD_REQUEST,
                content={"detail": "Invalid context JSON. Ensure it is a valid JSON object."},
            )

    # 2. Validate and preprocess the image (type, size, dimensions, re-encode)
    image_bytes, mime_type = await validate_and_preprocess(image)

    # Get dimensions string for metadata (uses the validated bytes)
    dimensions = get_image_dimensions(image_bytes)

    logger.info(
        "Transcription request received – file: %s, size: %d bytes, dimensions: %s",
        image.filename,
        len(image_bytes),
        dimensions,
    )

    # 3. Transcribe via Claude AI
    result = await transcribe_image(
        image_bytes=image_bytes,
        mime_type=mime_type,
        context=parsed_context,
        image_dimensions=dimensions,
    )

    return result
