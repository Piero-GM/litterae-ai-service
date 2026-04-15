"""
Request models for the Litterae AI transcription endpoint.
"""

from typing import Optional

from pydantic import BaseModel, Field


class TranscriptionContext(BaseModel):
    """Optional contextual metadata provided by the caller to improve accuracy."""

    language: Optional[str] = Field(
        default=None,
        description="Expected language of the manuscript (e.g. 'Latin', 'Middle English').",
        examples=["Latin"],
    )
    date_estimate: Optional[str] = Field(
        default=None,
        alias="dateEstimate",
        description="Rough date or period of the manuscript (e.g. '13th century').",
        examples=["13th century"],
    )
    region: Optional[str] = Field(
        default=None,
        description="Geographic region of origin (e.g. 'Northern France').",
        examples=["Northern France"],
    )

    model_config = {"populate_by_name": True}
