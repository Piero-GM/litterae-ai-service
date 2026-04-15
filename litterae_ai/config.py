"""
Configuration module for Litterae AI service.
Uses Pydantic Settings to load and validate environment variables.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Anthropic / Claude AI settings
    anthropic_api_key: str

    # Claude model to use for transcription
    claude_model: str = "claude-3-5-sonnet-20241022"

    # Service settings
    app_name: str = "Litterae AI Service"
    app_version: str = "1.0.0"
    debug: bool = False

    # CORS – comma-separated list of allowed origins
    cors_origins: str = "http://localhost:3000,http://localhost:5173"

    # Image validation limits
    max_file_size_mb: int = 20          # Maximum upload size in megabytes
    max_image_width: int = 10000        # Maximum image width in pixels
    max_image_height: int = 10000       # Maximum image height in pixels

    # Allowed MIME types for uploaded images
    allowed_image_types: list[str] = [
        "image/jpeg",
        "image/png",
        "image/tiff",
        "image/webp",
    ]

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse the comma-separated CORS origins string into a list."""
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance (loaded once at startup)."""
    return Settings()
