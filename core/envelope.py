from __future__ import annotations

from dataclasses import dataclass
from time import perf_counter
from typing import Any
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


@dataclass(slots=True)
class AppError(Exception):
    status_code: int
    code: str
    message: str
    source: str = "gateway"


def success_response(
    request: Request,
    data: Any,
    *,
    source: str,
    status_code: int = 200,
    cached_at: str | None = None,
    cache_hit: bool | None = None,
) -> JSONResponse:
    payload = {
        "success": True,
        "data": data,
        "meta": _build_meta(
            request,
            source=source,
            cached_at=cached_at,
            cache_hit=cache_hit,
        ),
    }
    return JSONResponse(status_code=status_code, content=payload)


def error_response(
    request: Request,
    *,
    status_code: int,
    code: str,
    message: str,
    source: str = "gateway",
) -> JSONResponse:
    payload = {
        "success": False,
        "data": None,
        "meta": _build_meta(request, source=source),
        "error": {
            "code": code,
            "message": message,
        },
    }
    return JSONResponse(status_code=status_code, content=payload)


async def app_error_handler(request: Request, exc: AppError) -> JSONResponse:
    return error_response(
        request,
        status_code=exc.status_code,
        code=exc.code,
        message=exc.message,
        source=exc.source,
    )


async def http_exception_handler(
    request: Request, exc: StarletteHTTPException
) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed."
    return error_response(
        request,
        status_code=exc.status_code,
        code=f"http_{exc.status_code}",
        message=detail,
        source="gateway",
    )


async def unexpected_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    return error_response(
        request,
        status_code=500,
        code="internal_server_error",
        message="Unexpected server error.",
        source="gateway",
    )


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    first_error = exc.errors()[0] if exc.errors() else {}
    location = ".".join(str(part) for part in first_error.get("loc", []))
    message = first_error.get("msg", "Invalid request.")
    if location:
        message = f"{location}: {message}"

    return error_response(
        request,
        status_code=422,
        code="validation_error",
        message=message,
        source="gateway",
    )


def _build_meta(
    request: Request,
    *,
    source: str,
    cached_at: str | None = None,
    cache_hit: bool | None = None,
) -> dict[str, Any]:
    started_at = getattr(request.state, "started_at", None)
    latency_ms = 0
    if started_at is not None:
        latency_ms = round((perf_counter() - started_at) * 1000)

    request_id = getattr(request.state, "request_id", None) or str(uuid4())
    meta: dict[str, Any] = {
        "source": source,
        "requestId": request_id,
        "latencyMs": latency_ms,
    }

    if cached_at is not None:
        meta["cachedAt"] = cached_at

    if cache_hit is not None:
        meta["cacheHit"] = cache_hit

    return meta
