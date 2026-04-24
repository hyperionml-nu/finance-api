from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timezone
import math
import re
from typing import Any

from core.cache import TTLCache, finance_cache
from core.config import settings
from core.envelope import AppError

try:
    import yfinance as yf
except ImportError:  # pragma: no cover - depends on local environment
    yf = None


UTC = timezone.utc


@dataclass(frozen=True, slots=True)
class ServicePayload:
    data: dict[str, Any]
    cache_hit: bool
    cached_at: str
    ttl_seconds: int
    source: str


class YFinanceService:
    def __init__(self, cache: TTLCache) -> None:
        self.cache = cache
        self.source = settings.upstream_source_name

    def get_quote(self, ticker: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        market_snapshot = self._get_market_snapshot(symbol)
        return self._derive_payload(
            market_snapshot,
            self._build_quote_payload(symbol, market_snapshot.data),
        )

    def get_profile(self, ticker: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        market_snapshot = self._get_market_snapshot(symbol)
        return self._derive_payload(
            market_snapshot,
            self._build_profile_payload(symbol, market_snapshot.data),
        )

    def get_price(self, ticker: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        market_snapshot = self._get_market_snapshot(symbol)
        return self._derive_payload(
            market_snapshot,
            self._build_price_payload(symbol, market_snapshot.data),
        )

    def get_key_stats(self, ticker: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        market_snapshot = self._get_market_snapshot(symbol)
        return self._derive_payload(
            market_snapshot,
            self._build_key_stats_payload(symbol, market_snapshot.data),
        )

    def get_history(self, ticker: str, period: str, interval: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        return self._get_or_load(
            key=f"history:{symbol}:{period}:{interval}",
            ttl_seconds=settings.history_cache_ttl_seconds,
            producer=lambda: self._fetch_history(symbol, period=period, interval=interval),
        )

    def get_latest_history(
        self, ticker: str, period: str, interval: str
    ) -> ServicePayload:
        history_payload = self.get_history(ticker, period, interval)
        points = history_payload.data.get("points") or []
        if not points:
            raise AppError(
                status_code=404,
                code="history_not_found",
                message=f"No historical data returned for ticker '{ticker}'.",
                source=self.source,
            )

        return self._derive_payload(
            history_payload,
            {
                "ticker": history_payload.data["ticker"],
                "period": history_payload.data["period"],
                "interval": history_payload.data["interval"],
                "currency": history_payload.data.get("currency"),
                "point": points[-1],
            },
        )

    def get_news(self, ticker: str, limit: int) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        return self._get_or_load(
            key=f"news:{symbol}:{limit}",
            ttl_seconds=settings.news_cache_ttl_seconds,
            producer=lambda: self._fetch_news(symbol, limit=limit),
        )

    def get_financials(self, ticker: str) -> ServicePayload:
        symbol = self._normalize_ticker(ticker)
        return self._get_or_load(
            key=f"financials:{symbol}",
            ttl_seconds=settings.financials_cache_ttl_seconds,
            producer=lambda: self._fetch_financials(symbol),
        )

    def get_income_statement(self, ticker: str) -> ServicePayload:
        return self._get_financial_statement(
            ticker,
            statement_key="incomeStatement",
            statement_type="incomeStatement",
        )

    def get_balance_sheet(self, ticker: str) -> ServicePayload:
        return self._get_financial_statement(
            ticker,
            statement_key="balanceSheet",
            statement_type="balanceSheet",
        )

    def get_cash_flow(self, ticker: str) -> ServicePayload:
        return self._get_financial_statement(
            ticker,
            statement_key="cashFlow",
            statement_type="cashFlow",
        )

    def _get_or_load(
        self,
        *,
        key: str,
        ttl_seconds: int,
        producer: Callable[[], dict[str, Any]],
    ) -> ServicePayload:
        cached_entry = self.cache.get(key)
        if cached_entry is not None:
            return ServicePayload(
                data=cached_entry.value,
                cache_hit=True,
                cached_at=cached_entry.cached_at_iso,
                ttl_seconds=ttl_seconds,
                source=self.source,
            )

        data = producer()
        cached_entry = self.cache.set(key, data, ttl_seconds)
        return ServicePayload(
            data=cached_entry.value,
            cache_hit=False,
            cached_at=cached_entry.cached_at_iso,
            ttl_seconds=ttl_seconds,
            source=self.source,
        )

    def _derive_payload(
        self, base_payload: ServicePayload, data: dict[str, Any]
    ) -> ServicePayload:
        return ServicePayload(
            data=data,
            cache_hit=base_payload.cache_hit,
            cached_at=base_payload.cached_at,
            ttl_seconds=base_payload.ttl_seconds,
            source=base_payload.source,
        )

    def _get_market_snapshot(self, ticker: str) -> ServicePayload:
        return self._get_or_load(
            key=f"market-snapshot:{ticker}",
            ttl_seconds=settings.quote_cache_ttl_seconds,
            producer=lambda: self._fetch_market_snapshot(ticker),
        )

    def _fetch_market_snapshot(self, ticker: str) -> dict[str, Any]:
        ticker_client = self._ticker_client(ticker)
        info = self._to_dict(getattr(ticker_client, "info", None))
        fast_info = self._to_dict(getattr(ticker_client, "fast_info", None))

        if not self._market_snapshot_has_data(info, fast_info):
            raise AppError(
                status_code=404,
                code="ticker_not_found",
                message=f"No market data returned for ticker '{ticker}'.",
                source=self.source,
            )

        return {
            "info": info,
            "fastInfo": fast_info,
        }

    def _build_quote_payload(
        self, ticker: str, market_snapshot: Mapping[str, Any]
    ) -> dict[str, Any]:
        info = self._to_dict(market_snapshot.get("info"))
        fast_info = self._to_dict(market_snapshot.get("fastInfo"))

        return {
            "ticker": ticker,
            "companyName": self._normalize_value(
                self._first_present(info.get("longName"), info.get("shortName"))
            ),
            "exchange": self._normalize_value(
                self._first_present(
                    info.get("fullExchangeName"),
                    info.get("exchange"),
                )
            ),
            "currency": self._normalize_value(
                self._first_present(info.get("currency"), fast_info.get("currency"))
            ),
            "marketState": self._normalize_value(info.get("marketState")),
            "price": self._number(
                self._first_present(
                    fast_info.get("lastPrice"),
                    info.get("currentPrice"),
                    info.get("regularMarketPrice"),
                )
            ),
            "open": self._number(
                self._first_present(
                    fast_info.get("open"),
                    info.get("regularMarketOpen"),
                )
            ),
            "high": self._number(
                self._first_present(
                    fast_info.get("dayHigh"),
                    info.get("regularMarketDayHigh"),
                )
            ),
            "low": self._number(
                self._first_present(
                    fast_info.get("dayLow"),
                    info.get("regularMarketDayLow"),
                )
            ),
            "previousClose": self._number(
                self._first_present(
                    fast_info.get("previousClose"),
                    info.get("previousClose"),
                )
            ),
            "volume": self._number(
                self._first_present(
                    fast_info.get("lastVolume"),
                    fast_info.get("volume"),
                    info.get("volume"),
                    info.get("regularMarketVolume"),
                )
            ),
            "marketCap": self._number(
                self._first_present(
                    fast_info.get("marketCap"),
                    info.get("marketCap"),
                )
            ),
            "peRatio": self._number(
                self._first_present(
                    info.get("trailingPE"),
                    info.get("forwardPE"),
                )
            ),
            "fiftyTwoWeekRange": {
                "low": self._number(
                    self._first_present(
                        fast_info.get("yearLow"),
                        info.get("fiftyTwoWeekLow"),
                    )
                ),
                "high": self._number(
                    self._first_present(
                        fast_info.get("yearHigh"),
                        info.get("fiftyTwoWeekHigh"),
                    )
                ),
            },
            "lastUpdatedAt": self._iso_from_epoch(
                self._first_present(
                    info.get("regularMarketTime"),
                    info.get("postMarketTime"),
                )
            ),
        }

    def _build_profile_payload(
        self, ticker: str, market_snapshot: Mapping[str, Any]
    ) -> dict[str, Any]:
        info = self._to_dict(market_snapshot.get("info"))

        return {
            "ticker": ticker,
            "companyName": self._normalize_value(
                self._first_present(info.get("longName"), info.get("shortName"))
            ),
            "shortName": self._normalize_value(info.get("shortName")),
            "longName": self._normalize_value(info.get("longName")),
            "exchange": self._normalize_value(
                self._first_present(
                    info.get("fullExchangeName"),
                    info.get("exchange"),
                )
            ),
            "currency": self._normalize_value(info.get("currency")),
            "sector": self._normalize_value(
                self._first_present(info.get("sector"), info.get("sectorDisp"))
            ),
            "industry": self._normalize_value(
                self._first_present(info.get("industry"), info.get("industryDisp"))
            ),
            "website": self._normalize_value(info.get("website")),
            "country": self._normalize_value(info.get("country")),
            "city": self._normalize_value(info.get("city")),
            "state": self._normalize_value(info.get("state")),
            "fullTimeEmployees": self._number(info.get("fullTimeEmployees")),
            "longBusinessSummary": self._normalize_value(
                self._first_present(
                    info.get("longBusinessSummary"),
                    info.get("description"),
                )
            ),
        }

    def _build_price_payload(
        self, ticker: str, market_snapshot: Mapping[str, Any]
    ) -> dict[str, Any]:
        quote_payload = self._build_quote_payload(ticker, market_snapshot)
        price = quote_payload.get("price")
        previous_close = quote_payload.get("previousClose")

        change = None
        change_percent = None
        if price is not None and previous_close not in (None, 0):
            change = price - previous_close
            change_percent = (change / previous_close) * 100

        return {
            "ticker": quote_payload["ticker"],
            "currency": quote_payload.get("currency"),
            "marketState": quote_payload.get("marketState"),
            "price": quote_payload.get("price"),
            "previousClose": quote_payload.get("previousClose"),
            "change": change,
            "changePercent": change_percent,
            "open": quote_payload.get("open"),
            "high": quote_payload.get("high"),
            "low": quote_payload.get("low"),
            "volume": quote_payload.get("volume"),
            "lastUpdatedAt": quote_payload.get("lastUpdatedAt"),
        }

    def _build_key_stats_payload(
        self, ticker: str, market_snapshot: Mapping[str, Any]
    ) -> dict[str, Any]:
        info = self._to_dict(market_snapshot.get("info"))
        fast_info = self._to_dict(market_snapshot.get("fastInfo"))

        return {
            "ticker": ticker,
            "currency": self._normalize_value(
                self._first_present(info.get("currency"), fast_info.get("currency"))
            ),
            "marketCap": self._number(
                self._first_present(
                    fast_info.get("marketCap"),
                    info.get("marketCap"),
                )
            ),
            "enterpriseValue": self._number(info.get("enterpriseValue")),
            "peRatio": self._number(info.get("trailingPE")),
            "forwardPe": self._number(info.get("forwardPE")),
            "beta": self._number(info.get("beta")),
            "averageVolume": self._number(
                self._first_present(
                    info.get("averageVolume"),
                    fast_info.get("threeMonthAverageVolume"),
                    fast_info.get("tenDayAverageVolume"),
                )
            ),
            "averageVolume10Day": self._number(
                self._first_present(
                    info.get("averageDailyVolume10Day"),
                    fast_info.get("tenDayAverageVolume"),
                )
            ),
            "sharesOutstanding": self._number(info.get("sharesOutstanding")),
            "floatShares": self._number(info.get("floatShares")),
            "dividendYield": self._number(info.get("dividendYield")),
        }

    def _fetch_history(self, ticker: str, *, period: str, interval: str) -> dict[str, Any]:
        ticker_client = self._ticker_client(ticker)
        history = ticker_client.history(
            period=period,
            interval=interval,
            auto_adjust=False,
            actions=True,
        )

        if history is None or getattr(history, "empty", True):
            raise AppError(
                status_code=404,
                code="history_not_found",
                message=f"No historical data returned for ticker '{ticker}'.",
                source=self.source,
            )

        points: list[dict[str, Any]] = []
        for index, row in history.iterrows():
            points.append(
                {
                    "timestamp": self._normalize_value(index),
                    "open": self._number(row.get("Open")),
                    "high": self._number(row.get("High")),
                    "low": self._number(row.get("Low")),
                    "close": self._number(row.get("Close")),
                    "volume": self._number(row.get("Volume")),
                    "dividends": self._number(row.get("Dividends")),
                    "stockSplits": self._number(row.get("Stock Splits")),
                }
            )

        return {
            "ticker": ticker,
            "period": period,
            "interval": interval,
            "currency": self._to_dict(getattr(ticker_client, "info", None)).get("currency"),
            "count": len(points),
            "points": points,
        }

    def _fetch_news(self, ticker: str, *, limit: int) -> dict[str, Any]:
        ticker_client = self._ticker_client(ticker)
        raw_news = getattr(ticker_client, "news", None) or []

        items: list[dict[str, Any]] = []
        for entry in raw_news[:limit]:
            content = entry.get("content") if isinstance(entry, Mapping) else None
            if not isinstance(content, Mapping):
                content = {}

            provider = content.get("provider") if isinstance(content.get("provider"), Mapping) else {}
            thumbnail_data = content.get("thumbnail") if isinstance(content.get("thumbnail"), Mapping) else entry.get("thumbnail")
            thumbnail = self._extract_thumbnail_url(thumbnail_data)
            related_tickers = (
                entry.get("relatedTickers")
                or content.get("symbols")
                or self._extract_finance_tickers(content.get("finance"))
            )
            link = self._extract_news_link(entry, content)

            items.append(
                {
                    "id": self._normalize_value(
                        content.get("id") or entry.get("uuid") or entry.get("id")
                    ),
                    "title": self._normalize_value(
                        content.get("title") or entry.get("title")
                    ),
                    "publisher": self._normalize_value(
                        provider.get("displayName") or entry.get("publisher")
                    ),
                    "link": self._normalize_value(link),
                    "publishedAt": self._normalize_value(
                        content.get("pubDate")
                        or content.get("displayTime")
                        or self._iso_from_epoch(entry.get("providerPublishTime"))
                    ),
                    "summary": self._normalize_value(
                        content.get("summary")
                        or content.get("description")
                        or entry.get("summary")
                        or entry.get("description")
                    ),
                    "type": self._normalize_value(
                        content.get("contentType")
                        or entry.get("type")
                        or entry.get("contentType")
                    ),
                    "relatedTickers": self._normalize_related_tickers(related_tickers),
                    "thumbnail": thumbnail,
                }
            )

        return {
            "ticker": ticker,
            "count": len(items),
            "items": items,
        }

    def _extract_news_link(self, entry: Mapping[str, Any], content: Mapping[str, Any]) -> Any:
        if isinstance(content.get("clickThroughUrl"), Mapping):
            url = content["clickThroughUrl"].get("url")
            if url:
                return url

        if isinstance(content.get("canonicalUrl"), Mapping):
            url = content["canonicalUrl"].get("url")
            if url:
                return url

        return entry.get("link")

    def _extract_thumbnail_url(self, thumbnail_data: Any) -> str | None:
        if not isinstance(thumbnail_data, Mapping):
            return None

        resolutions = thumbnail_data.get("resolutions") or []
        if resolutions and isinstance(resolutions[0], Mapping):
            return self._normalize_value(resolutions[0].get("url"))

        return self._normalize_value(thumbnail_data.get("originalUrl"))

    def _extract_finance_tickers(self, finance_data: Any) -> list[str]:
        if not isinstance(finance_data, Mapping):
            return []

        symbols = finance_data.get("symbols")
        if isinstance(symbols, Sequence) and not isinstance(
            symbols, (str, bytes, bytearray)
        ):
            extracted: list[str] = []
            for item in symbols:
                if isinstance(item, Mapping):
                    value = item.get("symbol")
                    if value:
                        extracted.append(str(value).upper())
                elif item:
                    extracted.append(str(item).upper())
            return extracted

        return []

    def _fetch_financials(self, ticker: str) -> dict[str, Any]:
        ticker_client = self._ticker_client(ticker)
        info = self._to_dict(getattr(ticker_client, "info", None))
        income_statement = self._statement_to_records(
            getattr(ticker_client, "income_stmt", None)
        )
        balance_sheet = self._statement_to_records(
            getattr(ticker_client, "balance_sheet", None)
        )
        cash_flow = self._statement_to_records(getattr(ticker_client, "cashflow", None))

        if not any((income_statement, balance_sheet, cash_flow)):
            raise AppError(
                status_code=404,
                code="financials_not_found",
                message=f"No financial statements returned for ticker '{ticker}'.",
                source=self.source,
            )

        return {
            "ticker": ticker,
            "currency": info.get("financialCurrency") or info.get("currency"),
            "incomeStatement": income_statement,
            "balanceSheet": balance_sheet,
            "cashFlow": cash_flow,
        }

    def _get_financial_statement(
        self,
        ticker: str,
        *,
        statement_key: str,
        statement_type: str,
    ) -> ServicePayload:
        financials_payload = self.get_financials(ticker)
        statements = financials_payload.data.get(statement_key) or []
        if not statements:
            raise AppError(
                status_code=404,
                code=f"{statement_type}_not_found",
                message=f"No {statement_type} data returned for ticker '{ticker}'.",
                source=self.source,
            )

        return self._derive_payload(
            financials_payload,
            {
                "ticker": financials_payload.data["ticker"],
                "statementType": statement_type,
                "currency": financials_payload.data.get("currency"),
                "count": len(statements),
                "statements": statements,
            },
        )

    def _ticker_client(self, ticker: str) -> Any:
        if yf is None:
            raise AppError(
                status_code=500,
                code="missing_dependency",
                message="yfinance is not installed. Install dependencies from requirements.txt.",
                source="gateway",
            )
        return yf.Ticker(ticker)

    def _normalize_ticker(self, ticker: str) -> str:
        value = ticker.strip().upper()
        if not value:
            raise AppError(
                status_code=422,
                code="invalid_ticker",
                message="Ticker must be a non-empty symbol.",
                source="gateway",
            )
        return value

    def _statement_to_records(self, frame: Any) -> list[dict[str, Any]]:
        if frame is None or getattr(frame, "empty", True):
            return []

        records: list[dict[str, Any]] = []
        for column in frame.columns:
            period_record: dict[str, Any] = {
                "asOfDate": self._normalize_value(column),
            }
            column_series = frame[column]
            for metric_name, metric_value in column_series.items():
                period_record[self._normalize_key(metric_name)] = self._normalize_value(
                    metric_value
                )
            records.append(period_record)

        return records

    def _normalize_related_tickers(self, value: Any) -> list[str]:
        if value is None:
            return []

        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            return [str(item).upper() for item in value if item]

        return [str(value).upper()]

    def _to_dict(self, value: Any) -> dict[str, Any]:
        if value is None:
            return {}

        if isinstance(value, dict):
            return value

        if hasattr(value, "items"):
            try:
                return dict(value.items())
            except Exception:
                return {}

        try:
            return dict(value)
        except Exception:
            return {}

    def _market_snapshot_has_data(
        self, info: Mapping[str, Any], fast_info: Mapping[str, Any]
    ) -> bool:
        return any(
            (
                info.get("longName"),
                info.get("shortName"),
                info.get("regularMarketPrice"),
                info.get("marketCap"),
                fast_info.get("lastPrice"),
                fast_info.get("marketCap"),
            )
        )

    def _first_present(self, *values: Any) -> Any:
        for value in values:
            if value is None:
                continue

            try:
                if isinstance(value, float) and math.isnan(value):
                    continue
            except Exception:
                pass

            return value

        return None

    def _normalize_value(self, value: Any) -> Any:
        if value is None:
            return None

        if hasattr(value, "item"):
            try:
                value = value.item()
            except Exception:
                pass

        if isinstance(value, (datetime, date)):
            return value.isoformat()

        if isinstance(value, Mapping):
            return {
                str(key): self._normalize_value(item)
                for key, item in value.items()
            }

        if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
            return [self._normalize_value(item) for item in value]

        try:
            if value != value:
                return None
        except Exception:
            pass

        return value

    def _normalize_key(self, raw_key: Any) -> str:
        text = re.sub(r"[^0-9A-Za-z]+", " ", str(raw_key)).strip()
        if not text:
            return "value"

        parts = text.split()
        first = parts[0]
        return first[:1].lower() + first[1:] + "".join(
            part[:1].upper() + part[1:] for part in parts[1:]
        )

    def _number(self, value: Any) -> int | float | None:
        normalized = self._normalize_value(value)
        if normalized is None:
            return None

        if isinstance(normalized, bool):
            return int(normalized)

        if isinstance(normalized, (int, float)):
            if isinstance(normalized, float) and math.isnan(normalized):
                return None
            return normalized

        return None

    def _iso_from_epoch(self, value: Any) -> str | None:
        epoch = self._number(value)
        if epoch is None:
            return None

        return datetime.fromtimestamp(epoch, tz=UTC).isoformat()


finance_service = YFinanceService(cache=finance_cache)
