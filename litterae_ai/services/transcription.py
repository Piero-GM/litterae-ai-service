"""
Transcription service – Claude AI integration.

This module is the heart of the Litterae AI service.  It:
  1. Builds a detailed system prompt that instructs Claude to behave as an
     expert palaeographer.
  2. Sends the manuscript image (base64-encoded) to the Claude API using the
     vision capability of the messages endpoint.
  3. Parses the structured JSON response returned by Claude into the
     application's Pydantic response models.

Claude API reference: https://docs.anthropic.com/en/api/messages
"""

import base64
import json
import logging
import time
from typing import Optional

import anthropic

from litterae_ai.config import get_settings
from litterae_ai.models.request import TranscriptionContext
from litterae_ai.models.response import (
    TranscribeResponse,
    TranscriptionMetadata,
    TranscriptionSegment,
)
from litterae_ai.utils.errors import AIServiceError

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System prompt
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """You are an expert palaeographer specialising in the transcription
of historical manuscripts. Your task is to produce a faithful, scholarly transcription
of the manuscript image provided.

TRANSCRIPTION RULES:
1. Preserve the EXACT original spelling, punctuation, capitalisation, and abbreviations.
   Do NOT modernise the language under any circumstances.
2. Transcribe each line of text as a separate segment.
3. When a word or phrase is unclear, mark it as [unclear: option1/option2] listing
   your best guesses separated by a slash.  Use [illegible] only when you cannot
   propose any reading.
4. Preserve original line breaks; do not merge or reflow lines.
5. If a line contains only decorative elements or is blank, include it as an empty
   segment with a note.

OUTPUT FORMAT:
Respond ONLY with a valid JSON object that matches this schema exactly.
Do not include any prose, markdown code fences, or extra keys.

{
  "full_text": "<complete transcription, lines joined with \\n>",
  "segments": [
    {
      "line_number": 1,
      "text": "<transcribed text for this line>",
      "confidence": 0.95,
      "notes": "<optional palaeographic notes or null>"
    }
  ],
  "language_detected": "<language name or null>",
  "estimated_accuracy": 0.90
}

Confidence and estimated_accuracy are floating-point numbers in the range [0.0, 1.0]
where 1.0 means completely certain.
"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


async def transcribe_image(
    image_bytes: bytes,
    mime_type: str,
    context: Optional[TranscriptionContext],
    image_dimensions: Optional[str],
) -> TranscribeResponse:
    """
    Send a manuscript image to Claude and return a structured transcription.

    Args:
        image_bytes:      Raw image bytes (JPEG or PNG after preprocessing).
        mime_type:        MIME type string for the image (e.g. 'image/jpeg').
        context:          Optional caller-supplied context (language, date, region).
        image_dimensions: Optional string like '1024x768' for the metadata field.

    Returns:
        A fully populated TranscribeResponse instance.

    Raises:
        AIServiceError: On any Anthropic API or response-parsing error.
    """
    settings = get_settings()

    # Build the user message, optionally incorporating caller-supplied context
    user_text = _build_user_message(context)

    # Base64-encode the image so it can be sent in the API request body
    b64_image = base64.standard_b64encode(image_bytes).decode("utf-8")

    # Initialise the Anthropic client (reads ANTHROPIC_API_KEY from environment)
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    start_time = time.monotonic()

    try:
        # Use the Claude messages API with vision (image block + text block)
        response = await client.messages.create(
            model=settings.claude_model,
            max_tokens=4096,
            system=_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": mime_type,
                                "data": b64_image,
                            },
                        },
                        {
                            "type": "text",
                            "text": user_text,
                        },
                    ],
                }
            ],
        )
    except anthropic.APIConnectionError as exc:
        logger.error("Could not reach Anthropic API: %s", exc)
        raise AIServiceError("Could not connect to the AI transcription service.") from exc
    except anthropic.RateLimitError as exc:
        logger.warning("Anthropic rate limit hit: %s", exc)
        raise AIServiceError(
            "AI service rate limit exceeded. Please retry in a moment."
        ) from exc
    except anthropic.APIStatusError as exc:
        logger.error("Anthropic API error %s: %s", exc.status_code, exc.message)
        raise AIServiceError(
            f"AI service returned an error (HTTP {exc.status_code})."
        ) from exc

    processing_ms = int((time.monotonic() - start_time) * 1000)

    # Extract the text content from the first response block
    raw_text = _extract_text_content(response)

    # Parse Claude's JSON output into our response models
    transcription_data = _parse_claude_response(raw_text)

    segments = [
        TranscriptionSegment(
            line_number=seg.get("line_number", idx + 1),
            text=seg.get("text", ""),
            confidence=float(seg.get("confidence", 0.5)),
            notes=seg.get("notes"),
        )
        for idx, seg in enumerate(transcription_data.get("segments", []))
    ]

    metadata = TranscriptionMetadata(
        processing_time_ms=processing_ms,
        language_detected=transcription_data.get("language_detected"),
        estimated_accuracy=float(transcription_data.get("estimated_accuracy", 0.5)),
        model_used=settings.claude_model,
        image_dimensions=image_dimensions,
    )

    return TranscribeResponse(
        full_text=transcription_data.get("full_text", ""),
        segments=segments,
        metadata=metadata,
    )


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _build_user_message(context: Optional[TranscriptionContext]) -> str:
    """
    Compose the user-facing portion of the Claude prompt, including any
    contextual hints supplied by the caller.
    """
    lines = ["Please transcribe the manuscript image provided."]

    if context:
        hints: list[str] = []
        if context.language:
            hints.append(f"- Expected language: {context.language}")
        if context.date_estimate:
            hints.append(f"- Estimated date: {context.date_estimate}")
        if context.region:
            hints.append(f"- Region of origin: {context.region}")

        if hints:
            lines.append("\nContextual information provided by the researcher:")
            lines.extend(hints)
            lines.append(
                "\nUse this context to improve your reading, but do not let it "
                "override what you actually see in the image."
            )

    lines.append("\nReturn ONLY the JSON object described in the system prompt.")
    return "\n".join(lines)


def _extract_text_content(response: anthropic.types.Message) -> str:
    """
    Pull the raw text out of the first content block of a Claude response.
    Raises AIServiceError if no text block is found.
    """
    for block in response.content:
        if hasattr(block, "text"):
            return block.text
    raise AIServiceError("AI model returned an empty response.")


def _parse_claude_response(raw_text: str) -> dict:
    """
    Parse Claude's raw text output as JSON.

    Claude is instructed to return only JSON, but may occasionally include
    markdown fences (```json … ```) – we strip those defensively.

    Raises:
        AIServiceError: If the text cannot be parsed as valid JSON or does not
                        contain the expected keys.
    """
    text = raw_text.strip()

    # Strip optional markdown code fences
    if text.startswith("```"):
        lines = text.splitlines()
        # Remove opening fence (```json or ```)
        lines = lines[1:]
        # Remove closing fence
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse Claude JSON response: %s\nRaw text: %s", exc, raw_text)
        raise AIServiceError(
            "AI model returned an unparseable response. Please try again."
        ) from exc

    # Basic structural validation
    required_keys = {"full_text", "segments"}
    missing = required_keys - data.keys()
    if missing:
        logger.error("Claude response missing keys %s. Data: %s", missing, data)
        raise AIServiceError(
            "AI model response is missing required fields. Please try again."
        )

    return data
