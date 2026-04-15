"""
Litterae AI – FastAPI application entry point.

Responsibilities:
  - Create and configure the FastAPI application instance.
  - Register CORS middleware (for the React frontend).
  - Mount the /api/v1 router (transcription endpoint).
  - Expose a GET /health endpoint.
  - Register global exception handlers for clean JSON error responses.
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from litterae_ai.config import get_settings
from litterae_ai.routes.transcribe import router as transcribe_router

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Lifespan (startup / shutdown hooks)
# ---------------------------------------------------------------------------


@asynccontextmanager
async def lifespan(app: FastAPI):  # noqa: ANN001
    """Run startup logic before the server begins accepting requests."""
    settings = get_settings()
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    logger.info("CORS origins: %s", settings.cors_origins_list)
    yield
    logger.info("Shutting down %s", settings.app_name)


# ---------------------------------------------------------------------------
# Application factory
# ---------------------------------------------------------------------------


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "AI-powered palaeography transcription microservice. "
            "Transcribes historical manuscript images using Claude AI."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ------------------------------------------------------------------
    # CORS middleware
    # Allows the React frontend (running on localhost during development)
    # to call the API directly from the browser.
    # ------------------------------------------------------------------
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ------------------------------------------------------------------
    # Request timing middleware (adds X-Process-Time header)
    # ------------------------------------------------------------------
    @app.middleware("http")
    async def add_process_time_header(request: Request, call_next):
        start = time.monotonic()
        response = await call_next(request)
        response.headers["X-Process-Time"] = f"{(time.monotonic() - start) * 1000:.1f}ms"
        return response

    # ------------------------------------------------------------------
    # Health check
    # ------------------------------------------------------------------
    @app.get(
        "/health",
        tags=["Health"],
        summary="Health check",
        description="Returns service health status. Used by load balancers and monitoring.",
    )
    async def health() -> dict:
        return {
            "status": "ok",
            "service": settings.app_name,
            "version": settings.app_version,
        }

    # ------------------------------------------------------------------
    # API routes
    # ------------------------------------------------------------------
    app.include_router(
        transcribe_router,
        prefix="/api/v1",
        tags=["Transcription"],
    )

    # ------------------------------------------------------------------
    # Global exception handler – convert unhandled exceptions to JSON
    # ------------------------------------------------------------------
    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled exception for %s %s", request.method, request.url)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected internal error occurred."},
        )

    return app


# ---------------------------------------------------------------------------
# Module-level app instance (used by Uvicorn / Gunicorn)
# ---------------------------------------------------------------------------

app = create_app()
