from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Request
from fastapi.concurrency import run_in_threadpool

from core.config import settings
from core.envelope import success_response
from models.responses import (
    ErrorEnvelope,
    FinancialsEnvelope,
    FinancialStatementEnvelope,
    HistoryEnvelope,
    KeyStatsEnvelope,
    LatestHistoryEnvelope,
    NewsEnvelope,
    PriceEnvelope,
    ProfileEnvelope,
    QuoteEnvelope,
)
from services.yfinance_service import finance_service


HistoryPeriod = Literal["1d", "5d", "1mo", "3mo", "6mo", "1y", "5y"]
HistoryInterval = Literal["1m", "5m", "1h", "1d"]

router = APIRouter(prefix=settings.finance_prefix, tags=["finance"])

error_responses = {
    404: {"model": ErrorEnvelope},
    422: {"model": ErrorEnvelope},
    429: {"model": ErrorEnvelope},
    500: {"model": ErrorEnvelope},
    502: {"model": ErrorEnvelope},
}


def _service_response(request: Request, payload):
    response = success_response(
        request,
        data=payload.data,
        source=payload.source,
        cached_at=payload.cached_at,
        cache_hit=payload.cache_hit,
    )
    response.headers["Cache-Control"] = f"public, max-age={payload.ttl_seconds}"
    return response


@router.get("/quote/{ticker}", response_model=QuoteEnvelope, responses=error_responses)
async def get_quote(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_quote, ticker)
    return _service_response(request, payload)


@router.get("/profile/{ticker}", response_model=ProfileEnvelope, responses=error_responses)
async def get_profile(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_profile, ticker)
    return _service_response(request, payload)


@router.get("/price/{ticker}", response_model=PriceEnvelope, responses=error_responses)
async def get_price(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_price, ticker)
    return _service_response(request, payload)


@router.get(
    "/key-stats/{ticker}",
    response_model=KeyStatsEnvelope,
    responses=error_responses,
)
async def get_key_stats(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_key_stats, ticker)
    return _service_response(request, payload)


@router.get("/history/{ticker}", response_model=HistoryEnvelope, responses=error_responses)
async def get_history(
    ticker: str,
    request: Request,
    period: Annotated[
        HistoryPeriod,
        Query(description="Supported period values from the module report."),
    ] = settings.default_history_period,
    interval: Annotated[
        HistoryInterval,
        Query(description="Supported interval values from the module report."),
    ] = settings.default_history_interval,
):
    payload = await run_in_threadpool(
        finance_service.get_history,
        ticker,
        period,
        interval,
    )
    return _service_response(request, payload)


@router.get(
    "/history/{ticker}/latest",
    response_model=LatestHistoryEnvelope,
    responses=error_responses,
)
async def get_latest_history(
    ticker: str,
    request: Request,
    period: Annotated[
        HistoryPeriod,
        Query(description="Supported period values from the module report."),
    ] = settings.default_history_period,
    interval: Annotated[
        HistoryInterval,
        Query(description="Supported interval values from the module report."),
    ] = settings.default_history_interval,
):
    payload = await run_in_threadpool(
        finance_service.get_latest_history,
        ticker,
        period,
        interval,
    )
    return _service_response(request, payload)


@router.get("/news/{ticker}", response_model=NewsEnvelope, responses=error_responses)
async def get_news(
    ticker: str,
    request: Request,
    limit: Annotated[
        int,
        Query(
            ge=1,
            le=settings.max_news_limit,
            description="Maximum number of news items to return.",
        ),
    ] = settings.default_news_limit,
):
    payload = await run_in_threadpool(finance_service.get_news, ticker, limit)
    return _service_response(request, payload)


@router.get(
    "/financials/{ticker}",
    response_model=FinancialsEnvelope,
    responses=error_responses,
)
async def get_financials(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_financials, ticker)
    return _service_response(request, payload)


@router.get(
    "/financials/{ticker}/income-statement",
    response_model=FinancialStatementEnvelope,
    responses=error_responses,
)
async def get_income_statement(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_income_statement, ticker)
    return _service_response(request, payload)


@router.get(
    "/financials/{ticker}/balance-sheet",
    response_model=FinancialStatementEnvelope,
    responses=error_responses,
)
async def get_balance_sheet(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_balance_sheet, ticker)
    return _service_response(request, payload)


@router.get(
    "/financials/{ticker}/cash-flow",
    response_model=FinancialStatementEnvelope,
    responses=error_responses,
)
async def get_cash_flow(ticker: str, request: Request):
    payload = await run_in_threadpool(finance_service.get_cash_flow, ticker)
    return _service_response(request, payload)
