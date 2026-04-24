from __future__ import annotations

from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.config import settings
from core.envelope import (
    AppError,
    app_error_handler,
    error_response,
    http_exception_handler,
    success_response,
    unexpected_exception_handler,
    validation_exception_handler,
)
from core.rate_limit import InMemoryRateLimiter, RateLimitDecision
from models.responses import ErrorEnvelope, HealthEnvelope
from routers.finance import router as finance_router


rate_limiter = InMemoryRateLimiter(
    max_requests=settings.rate_limit_per_window,
    window_seconds=settings.rate_limit_window_seconds,
)


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        description=settings.app_description,
        version=settings.app_version,
        docs_url=settings.docs_url,
        openapi_url=settings.openapi_url,
    )

    app.add_exception_handler(AppError, app_error_handler)
    app.add_exception_handler(RequestValidationError, validation_exception_handler)
    app.add_exception_handler(StarletteHTTPException, http_exception_handler)
    app.add_exception_handler(Exception, unexpected_exception_handler)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_allowed_origins),
        allow_credentials=False,
        allow_methods=["GET", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            settings.request_id_header,
            "X-RateLimit-Limit",
            "X-RateLimit-Remaining",
            "X-RateLimit-Reset",
            "Retry-After",
        ],
    )

    @app.middleware("http")
    async def attach_request_context(request: Request, call_next):
        request.state.started_at = perf_counter()
        request.state.request_id = (
            request.headers.get(settings.request_id_header) or str(uuid4())
        )
        request.state.rate_limit = rate_limiter.check(_client_identifier(request))

        decision: RateLimitDecision = request.state.rate_limit
        if not decision.allowed:
            response = error_response(
                request,
                status_code=429,
                code="rate_limit_exceeded",
                message="Too many requests. Try again shortly.",
                source="gateway",
            )
            response.headers["Retry-After"] = str(decision.retry_after_seconds or 1)
            response.headers["Cache-Control"] = "no-store"
            _apply_common_headers(response, request)
            return response

        response = await call_next(request)
        _apply_common_headers(response, request)
        return response

    @app.get("/", response_model=HealthEnvelope, responses={429: {"model": ErrorEnvelope}})
    async def root(request: Request):
        response = success_response(
            request,
            data={
                "name": settings.app_name,
                "version": settings.app_version,
                "environment": settings.environment,
                "deploymentTarget": settings.deployment_target,
                "upstream": f"{settings.upstream_source_name} via {settings.upstream_adapter_name}",
                "availableRoutes": [
                    f"{settings.finance_prefix}/quote/{{ticker}}",
                    f"{settings.finance_prefix}/profile/{{ticker}}",
                    f"{settings.finance_prefix}/price/{{ticker}}",
                    f"{settings.finance_prefix}/key-stats/{{ticker}}",
                    f"{settings.finance_prefix}/history/{{ticker}}",
                    f"{settings.finance_prefix}/history/{{ticker}}/latest",
                    f"{settings.finance_prefix}/news/{{ticker}}",
                    f"{settings.finance_prefix}/financials/{{ticker}}",
                    f"{settings.finance_prefix}/financials/{{ticker}}/income-statement",
                    f"{settings.finance_prefix}/financials/{{ticker}}/balance-sheet",
                    f"{settings.finance_prefix}/financials/{{ticker}}/cash-flow",
                ],
            },
            source="gateway",
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get(
        "/health",
        response_model=HealthEnvelope,
        responses={429: {"model": ErrorEnvelope}},
    )
    async def health(request: Request):
        response = success_response(
            request,
            data={
                "name": settings.app_name,
                "version": settings.app_version,
                "environment": settings.environment,
                "deploymentTarget": settings.deployment_target,
                "upstream": f"{settings.upstream_source_name} via {settings.upstream_adapter_name}",
                "availableRoutes": [settings.finance_prefix],
            },
            source="gateway",
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(finance_router)
    return app


def _client_identifier(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()

    if request.client and request.client.host:
        return request.client.host

    return "anonymous"


def _apply_common_headers(response, request: Request) -> None:
    response.headers[settings.request_id_header] = request.state.request_id

    decision: RateLimitDecision | None = getattr(request.state, "rate_limit", None)
    if decision is not None:
        response.headers["X-RateLimit-Limit"] = str(decision.limit)
        response.headers["X-RateLimit-Remaining"] = str(decision.remaining)
        response.headers["X-RateLimit-Reset"] = str(decision.reset_after_seconds)


app = create_app()
