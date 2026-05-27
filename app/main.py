import logging
from time import perf_counter

from fastapi import FastAPI, Request

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.context import (
    new_correlation_id,
    reset_correlation_id,
    set_correlation_id,
)
from app.core.logging import setup_logging


setup_logging(settings.log_level)

logger = logging.getLogger(__name__)

app = FastAPI(title=settings.app_name)
app.include_router(api_router)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    correlation_id = request.headers.get("X-Request-ID") or new_correlation_id()
    token = set_correlation_id(correlation_id)

    started_at = perf_counter()
    status_code = 500

    logger.info(
        "http request started method=%s path=%s client=%s",
        request.method,
        request.url.path,
        request.client.host if request.client else "-",
    )

    try:
        response = await call_next(request)
        status_code = response.status_code
        response.headers["X-Request-ID"] = correlation_id
        return response

    except Exception:
        logger.exception(
            "http request failed method=%s path=%s",
            request.method,
            request.url.path,
        )
        raise

    finally:
        duration_ms = (perf_counter() - started_at) * 1000

        logger.info(
            "http request finished method=%s path=%s status_code=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            status_code,
            duration_ms,
        )

        reset_correlation_id(token)


@app.get("/health", tags=["system"])
async def health() -> dict[str, str]:
    return {"status": "ok"}