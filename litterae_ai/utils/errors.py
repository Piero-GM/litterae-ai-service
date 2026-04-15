"""
Custom HTTP exceptions used throughout the Litterae AI service.
Centralizing them here keeps error handling consistent and easy to maintain.
"""

from fastapi import HTTPException, status


class UnsupportedMediaTypeError(HTTPException):
    """Raised when the uploaded file is not an accepted image type."""

    def __init__(self, media_type: str, allowed: list[str]) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Unsupported media type '{media_type}'. "
                f"Allowed types: {', '.join(allowed)}."
            ),
        )


class FileTooLargeError(HTTPException):
    """Raised when the uploaded file exceeds the configured size limit."""

    def __init__(self, size_bytes: int, max_bytes: int) -> None:
        super().__init__(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=(
                f"File size {size_bytes / (1024 * 1024):.2f} MB exceeds the "
                f"maximum allowed size of {max_bytes / (1024 * 1024):.0f} MB."
            ),
        )


class ImageDimensionError(HTTPException):
    """Raised when the image dimensions exceed configured limits."""

    def __init__(self, width: int, height: int, max_w: int, max_h: int) -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Image dimensions {width}x{height} exceed the maximum allowed "
                f"{max_w}x{max_h}."
            ),
        )


class InvalidImageError(HTTPException):
    """Raised when the uploaded file cannot be decoded as an image."""

    def __init__(self, detail: str = "The uploaded file is not a valid image.") -> None:
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=detail,
        )


class AIServiceError(HTTPException):
    """Raised when the upstream Claude AI service returns an error."""

    def __init__(self, detail: str = "The AI transcription service is unavailable.") -> None:
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=detail,
        )
