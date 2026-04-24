from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class MetaModel(BaseModel):
    source: str = Field(description="The upstream or internal component that produced the payload.")
    requestId: str = Field(description="Per-request identifier propagated in response headers.")
    latencyMs: int = Field(description="Gateway processing time in milliseconds.")
    cachedAt: str | None = Field(default=None, description="ISO timestamp when the cached payload was written.")
    cacheHit: bool | None = Field(default=None, description="True when the response was served from the in-memory TTL cache.")


class ErrorModel(BaseModel):
    code: str
    message: str


class RangeModel(BaseModel):
    low: float | None = None
    high: float | None = None


class HealthData(BaseModel):
    name: str
    version: str
    environment: str
    deploymentTarget: str
    upstream: str
    availableRoutes: list[str] = Field(default_factory=list)


class QuoteData(BaseModel):
    ticker: str
    companyName: str | None = None
    exchange: str | None = None
    currency: str | None = None
    marketState: str | None = None
    price: float | None = None
    open: float | None = None
    high: float | None = None
    low: float | None = None
    previousClose: float | None = None
    volume: int | float | None = None
    marketCap: int | float | None = None
    peRatio: float | None = None
    fiftyTwoWeekRange: RangeModel
    lastUpdatedAt: str | None = None


class ProfileData(BaseModel):
    ticker: str
    companyName: str | None = None
    shortName: str | None = None
    longName: str | None = None
    exchange: str | None = None
    currency: str | None = None
    sector: str | None = None
    industry: str | None = None
    website: str | None = None
    country: str | None = None
    city: str | None = None
    state: str | None = None
    fullTimeEmployees: int | float | None = None
    longBusinessSummary: str | None = None


class PriceData(BaseModel):
    ticker: str
    currency: str | None = None
    marketState: str | None = None
    price: float | None = None
    previousClose: float | None = None
    change: float | None = None
    changePercent: float | None = None
    open: float | None = None
    high: float | None = None
    low: float | None = None
    volume: int | float | None = None
    lastUpdatedAt: str | None = None


class KeyStatsData(BaseModel):
    ticker: str
    currency: str | None = None
    marketCap: int | float | None = None
    enterpriseValue: int | float | None = None
    peRatio: float | None = None
    forwardPe: float | None = None
    beta: float | None = None
    averageVolume: int | float | None = None
    averageVolume10Day: int | float | None = None
    sharesOutstanding: int | float | None = None
    floatShares: int | float | None = None
    dividendYield: float | None = None


class HistoryBar(BaseModel):
    timestamp: str
    open: float | None = None
    high: float | None = None
    low: float | None = None
    close: float | None = None
    volume: int | float | None = None
    dividends: float | None = None
    stockSplits: float | None = None


class HistoryData(BaseModel):
    ticker: str
    period: str
    interval: str
    currency: str | None = None
    count: int
    points: list[HistoryBar] = Field(default_factory=list)


class LatestHistoryData(BaseModel):
    ticker: str
    period: str
    interval: str
    currency: str | None = None
    point: HistoryBar


class NewsItem(BaseModel):
    id: str | None = None
    title: str | None = None
    publisher: str | None = None
    link: str | None = None
    publishedAt: str | None = None
    summary: str | None = None
    type: str | None = None
    relatedTickers: list[str] = Field(default_factory=list)
    thumbnail: str | None = None


class NewsData(BaseModel):
    ticker: str
    count: int
    items: list[NewsItem] = Field(default_factory=list)


class FinancialsData(BaseModel):
    ticker: str
    currency: str | None = None
    incomeStatement: list[dict[str, Any]] = Field(default_factory=list)
    balanceSheet: list[dict[str, Any]] = Field(default_factory=list)
    cashFlow: list[dict[str, Any]] = Field(default_factory=list)


class FinancialStatementData(BaseModel):
    ticker: str
    statementType: str
    currency: str | None = None
    count: int
    statements: list[dict[str, Any]] = Field(default_factory=list)


class HealthEnvelope(BaseModel):
    success: bool = True
    data: HealthData
    meta: MetaModel
    error: ErrorModel | None = None


class QuoteEnvelope(BaseModel):
    success: bool = True
    data: QuoteData
    meta: MetaModel
    error: ErrorModel | None = None


class ProfileEnvelope(BaseModel):
    success: bool = True
    data: ProfileData
    meta: MetaModel
    error: ErrorModel | None = None


class PriceEnvelope(BaseModel):
    success: bool = True
    data: PriceData
    meta: MetaModel
    error: ErrorModel | None = None


class KeyStatsEnvelope(BaseModel):
    success: bool = True
    data: KeyStatsData
    meta: MetaModel
    error: ErrorModel | None = None


class HistoryEnvelope(BaseModel):
    success: bool = True
    data: HistoryData
    meta: MetaModel
    error: ErrorModel | None = None


class LatestHistoryEnvelope(BaseModel):
    success: bool = True
    data: LatestHistoryData
    meta: MetaModel
    error: ErrorModel | None = None


class NewsEnvelope(BaseModel):
    success: bool = True
    data: NewsData
    meta: MetaModel
    error: ErrorModel | None = None


class FinancialsEnvelope(BaseModel):
    success: bool = True
    data: FinancialsData
    meta: MetaModel
    error: ErrorModel | None = None


class FinancialStatementEnvelope(BaseModel):
    success: bool = True
    data: FinancialStatementData
    meta: MetaModel
    error: ErrorModel | None = None


class ErrorEnvelope(BaseModel):
    success: bool = False
    data: None = None
    meta: MetaModel
    error: ErrorModel
