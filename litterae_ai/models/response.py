"""
Response models for the Litterae AI transcription endpoint.
"""

from typing import Optional

from pydantic import BaseModel, Field


class TranscriptionSegment(BaseModel):
    """A single transcribed line (segment) with its confidence score."""

    line_number: int = Field(description="1-based index of this line in the manuscript.")
    text: str = Field(description="Transcribed text for this line.")
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Confidence score in [0, 1] for this line's transcription.",
    )
    notes: Optional[str] = Field(
        default=None,
        description="Optional palaeographic notes (e.g. uncertain readings).",
    )


class TranscriptionMetadata(BaseModel):
    """Processing metadata returned alongside the transcription."""

    processing_time_ms: int = Field(
        description="Wall-clock time taken to process the request, in milliseconds."
    )
    language_detected: Optional[str] = Field(
        default=None,
        description="Language identified by the AI model.",
    )
    estimated_accuracy: float = Field(
        ge=0.0,
        le=1.0,
        description="Overall estimated accuracy of the transcription in [0, 1].",
    )
    model_used: str = Field(description="Identifier of the Claude model used.")
    image_dimensions: Optional[str] = Field(
        default=None,
        description="Dimensions of the processed image (e.g. '1024x768').",
    )


class TranscribeResponse(BaseModel):
    """Full response payload returned by POST /api/v1/transcribe."""

    full_text: str = Field(
        description="Complete transcription of the manuscript image."
    )
    segments: list[TranscriptionSegment] = Field(
        description="Line-by-line transcription segments with confidence scores."
    )
    metadata: TranscriptionMetadata = Field(
        description="Processing and model metadata."
    )
