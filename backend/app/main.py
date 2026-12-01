"""FastAPI entry (S1)."""

import asyncio
from contextlib import asynccontextmanager
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.exceptions import ApplicationError
from app.core.logging import get_logger
from app.core.rate_limit import limiter
from app.services.transcription_service import warm_local_model

settings = get_settings()
logger = get_logger(__name__)


async def _warm_local_whisper() -> None:
    try:
        await asyncio.to_thread(warm_local_model)
    except Exception as exc:
        logger.warning(
            "Local Whisper warm-up failed (cause=%s)",
            type(exc).__name__,
        )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Log process start and stop so ops can see the app is alive."""
    logger.info("Starting %s (%s)", settings.APP_NAME, settings.ENV)
    if settings.WHISPER_PROVIDER == "local":
        app.state.whisper_warmup_task = asyncio.create_task(_warm_local_whisper())
    yield
    logger.info("Shutting down %s", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
)
app.state.limiter = limiter

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router, prefix="/api/v1")


def _error_response(code: str, message: str, status_code: int) -> JSONResponse:
    """Build the API's stable, non-sensitive error envelope."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


@app.exception_handler(ApplicationError)
async def application_error_handler(
    request: Request,
    exc: ApplicationError,
) -> JSONResponse:
    """Return expected application failures without exposing internals."""
    return _error_response(exc.code, exc.message, exc.status_code)


@app.exception_handler(StarletteHTTPException)
async def http_error_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Keep framework and route HTTP errors in the same response format."""
    codes = {
        400: "BAD_REQUEST",
        401: "UNAUTHORIZED",
        403: "FORBIDDEN",
        404: "NOT_FOUND",
        409: "CONFLICT",
        413: "REQUEST_TOO_LARGE",
        422: "VALIDATION_ERROR",
        429: "RATE_LIMITED",
        502: "UPSTREAM_ERROR",
        503: "SERVICE_UNAVAILABLE",
    }
    message = exc.detail if isinstance(exc.detail, str) else "Request failed"
    response = _error_response(
        codes.get(exc.status_code, "HTTP_ERROR"),
        message,
        exc.status_code,
    )
    if exc.headers:
        response.headers.update(exc.headers)
    return response


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    request: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    """Avoid echoing request values or validation internals to clients."""
    return _error_response(
        "VALIDATION_ERROR",
        "Request validation failed",
        422,
    )


@app.exception_handler(RateLimitExceeded)
async def rate_limit_error_handler(
    request: Request,
    exc: RateLimitExceeded,
) -> JSONResponse:
    """Return a consistent response when a route's rate limit is exceeded."""
    return _error_response(
        "RATE_LIMITED",
        "Too many requests. Please try again later.",
        429,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    """Log unexpected failures while returning no stack trace or secret to clients."""
    logger.exception("Unhandled request error")
    return _error_response(
        "INTERNAL_SERVER_ERROR",
        "An unexpected error occurred",
        500,
    )


@app.middleware("http")
async def limit_upload_request_size(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Reject oversized multipart requests before parsing their file contents."""
    if request.url.path == "/api/v1/transcribe" and request.method == "POST":
        content_length = request.headers.get("content-length")
        max_request_bytes = (
            settings.MAX_AUDIO_SIZE_MB + settings.MAX_UPLOAD_REQUEST_OVERHEAD_MB
        ) * 1024 * 1024
        if content_length is not None:
            try:
                exceeds_limit = int(content_length) > max_request_bytes
            except ValueError:
                return _error_response(
                    "BAD_REQUEST",
                    "Invalid Content-Length header",
                    400,
                )
            if exceeds_limit:
                return _error_response(
                    "REQUEST_TOO_LARGE",
                    f"Audio uploads must not exceed {settings.MAX_AUDIO_SIZE_MB} MB",
                    413,
                )
    return await call_next(request)
