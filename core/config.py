from __future__ import annotations

from dataclasses import dataclass
import os


def _get_int_env(name: str, default: int) -> int:
    raw_value = os.getenv(name)
    if raw_value is None:
        return default

    try:
        return int(raw_value)
    except ValueError:
        return default


def _get_list_env(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw_value = os.getenv(name)
    if not raw_value:
        return default

    items = tuple(part.strip() for part in raw_value.split(",") if part.strip())
    return items or default


@dataclass(frozen=True, slots=True)
class Settings:
    app_name: str
    app_description: str
    app_version: str
    environment: str
    api_v1_prefix: str
    finance_prefix: str
    docs_url: str
    openapi_url: str
    request_id_header: str
    cors_allowed_origins: tuple[str, ...]
    rate_limit_per_window: int
    rate_limit_window_seconds: int
    cache_max_entries: int
    quote_cache_ttl_seconds: int
    history_cache_ttl_seconds: int
    news_cache_ttl_seconds: int
    financials_cache_ttl_seconds: int
    default_history_period: str
    default_history_interval: str
    default_news_limit: int
    max_news_limit: int
    upstream_source_name: str
    upstream_adapter_name: str
    deployment_target: str


settings = Settings(
    app_name=os.getenv("APP_NAME", "Financial Data API"),
    app_description=os.getenv(
        "APP_DESCRIPTION",
        "Minimal FastAPI wrapper around Yahoo Finance data for RapidAPI and Vercel deployment.",
    ),
    app_version=os.getenv("APP_VERSION", "0.1.0"),
    environment=os.getenv("APP_ENV", "development"),
    api_v1_prefix=os.getenv("API_V1_PREFIX", "/v1"),
    finance_prefix=os.getenv("FINANCE_PREFIX", "/v1/finance"),
    docs_url=os.getenv("DOCS_URL", "/docs"),
    openapi_url=os.getenv("OPENAPI_URL", "/openapi.json"),
    request_id_header=os.getenv("REQUEST_ID_HEADER", "X-Request-Id"),
    cors_allowed_origins=_get_list_env("CORS_ALLOWED_ORIGINS", ("*",)),
    rate_limit_per_window=_get_int_env("RATE_LIMIT_PER_WINDOW", 100),
    rate_limit_window_seconds=_get_int_env("RATE_LIMIT_WINDOW_SECONDS", 60),
    cache_max_entries=_get_int_env("CACHE_MAX_ENTRIES", 512),
    quote_cache_ttl_seconds=_get_int_env("QUOTE_CACHE_TTL_SECONDS", 900),
    history_cache_ttl_seconds=_get_int_env("HISTORY_CACHE_TTL_SECONDS", 900),
    news_cache_ttl_seconds=_get_int_env("NEWS_CACHE_TTL_SECONDS", 900),
    financials_cache_ttl_seconds=_get_int_env("FINANCIALS_CACHE_TTL_SECONDS", 3600),
    default_history_period=os.getenv("DEFAULT_HISTORY_PERIOD", "1mo"),
    default_history_interval=os.getenv("DEFAULT_HISTORY_INTERVAL", "1d"),
    default_news_limit=_get_int_env("DEFAULT_NEWS_LIMIT", 10),
    max_news_limit=_get_int_env("MAX_NEWS_LIMIT", 20),
    upstream_source_name=os.getenv("UPSTREAM_SOURCE_NAME", "Yahoo Finance"),
    upstream_adapter_name=os.getenv("UPSTREAM_ADAPTER_NAME", "yfinance"),
    deployment_target=os.getenv("DEPLOYMENT_TARGET", "Vercel Serverless"),
)
