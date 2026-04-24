# Financial Data API

`financial-api` is a read-only FastAPI service that exposes Yahoo Finance market data through `yfinance`. The project currently includes quote, profile, price, key stats, history, news, and financial statement endpoints, plus in-memory caching, request IDs, rate limiting, CORS, and Vercel routing.

## What Is Implemented

- FastAPI app entrypoint at `api/index.py`
- Finance router under `/v1/finance`
- Yahoo Finance integration through `services/yfinance_service.py`
- In-memory TTL caching for market snapshot, history, news, and financials responses
- In-memory per-client rate limiting
- Standard response envelope for success and error responses
- Interactive API docs through FastAPI
- Vercel deployment config in `vercel.json`

## Project Structure

```text
api/
  index.py                 FastAPI application entrypoint
core/
  cache.py                 In-memory TTL cache
  config.py                Environment-based settings
  envelope.py              Standard API response helpers
  rate_limit.py            In-memory rate limiter
models/
  responses.py             Pydantic response models
routers/
  finance.py               API route definitions
services/
  yfinance_service.py      Data fetching and normalization
vercel.json                Vercel routing/build config
requirements.txt           Python dependencies
```

## Dependencies

The project currently depends on:

- `fastapi`
- `uvicorn`
- `yfinance`
- `pandas`

## Run Locally

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn api.index:app --reload
```

Default local URLs:

- API root: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- OpenAPI schema: `http://127.0.0.1:8000/openapi.json`

## Response Format

Successful responses use this envelope:

```json
{
  "success": true,
  "data": {},
  "meta": {
    "source": "Yahoo Finance",
    "requestId": "generated-request-id",
    "latencyMs": 12,
    "cachedAt": "2026-04-24T18:30:00+00:00",
    "cacheHit": false
  }
}
```

Error responses use this envelope:

```json
{
  "success": false,
  "data": null,
  "meta": {
    "source": "gateway",
    "requestId": "generated-request-id",
    "latencyMs": 3
  },
  "error": {
    "code": "validation_error",
    "message": "query.limit: Input should be less than or equal to 20"
  }
}
```

## Headers

The API currently sets these operational headers:

- `X-Request-Id`
- `X-RateLimit-Limit`
- `X-RateLimit-Remaining`
- `X-RateLimit-Reset`
- `Retry-After` on `429 Too Many Requests`
- `Cache-Control`

## API Endpoints

Base finance prefix: `/v1/finance`

### Service Endpoints

#### `GET /`
Returns service metadata and a list of available finance routes.

#### `GET /health`
Returns basic service health metadata.

### Finance Endpoints

#### `GET /v1/finance/quote/{ticker}`
Returns a normalized market quote for the ticker.

#### `GET /v1/finance/profile/{ticker}`
Returns company profile data such as sector, industry, website, and business summary.

#### `GET /v1/finance/price/{ticker}`
Returns current price data including change and change percent.

#### `GET /v1/finance/key-stats/{ticker}`
Returns key market statistics such as market cap, PE ratios, beta, average volume, and dividend yield.

#### `GET /v1/finance/history/{ticker}`
Returns historical price bars.

Query parameters:

- `period`: one of `1d`, `5d`, `1mo`, `3mo`, `6mo`, `1y`, `5y`
- `interval`: one of `1m`, `5m`, `1h`, `1d`

Defaults:

- `period=1mo`
- `interval=1d`

#### `GET /v1/finance/history/{ticker}/latest`
Returns only the latest historical bar for the selected `period` and `interval`.

Query parameters:

- `period`: one of `1d`, `5d`, `1mo`, `3mo`, `6mo`, `1y`, `5y`
- `interval`: one of `1m`, `5m`, `1h`, `1d`

Defaults:

- `period=1mo`
- `interval=1d`

#### `GET /v1/finance/news/{ticker}`
Returns recent news items for the ticker.

Query parameters:

- `limit`: integer from `1` to `20`

Default:

- `limit=10`

#### `GET /v1/finance/financials/{ticker}`
Returns all currently exposed financial statement groups in one response:

- `incomeStatement`
- `balanceSheet`
- `cashFlow`

#### `GET /v1/finance/financials/{ticker}/income-statement`
Returns only the income statement records.

#### `GET /v1/finance/financials/{ticker}/balance-sheet`
Returns only the balance sheet records.

#### `GET /v1/finance/financials/{ticker}/cash-flow`
Returns only the cash flow records.

## Example Requests

```powershell
curl http://127.0.0.1:8000/v1/finance/quote/AAPL
curl "http://127.0.0.1:8000/v1/finance/history/AAPL?period=1mo&interval=1d"
curl "http://127.0.0.1:8000/v1/finance/news/AAPL?limit=5"
curl http://127.0.0.1:8000/v1/finance/financials/AAPL
```

## Supported Environment Variables

The application reads these settings from environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `Financial Data API` | Service name shown in metadata and docs |
| `APP_VERSION` | `0.1.0` | Service version |
| `APP_ENV` | `development` | Environment label in health responses |
| `FINANCE_PREFIX` | `/v1/finance` | Finance router prefix |
| `DOCS_URL` | `/docs` | Swagger UI path |
| `OPENAPI_URL` | `/openapi.json` | OpenAPI schema path |
| `REQUEST_ID_HEADER` | `X-Request-Id` | Request ID header name |
| `CORS_ALLOWED_ORIGINS` | `*` | Comma-separated allowed origins |
| `RATE_LIMIT_PER_WINDOW` | `100` | Allowed requests per window per client |
| `RATE_LIMIT_WINDOW_SECONDS` | `60` | Rate-limit window length |
| `CACHE_MAX_ENTRIES` | `512` | Maximum number of cache entries |
| `QUOTE_CACHE_TTL_SECONDS` | `900` | Cache TTL for market snapshot responses |
| `HISTORY_CACHE_TTL_SECONDS` | `900` | Cache TTL for history responses |
| `NEWS_CACHE_TTL_SECONDS` | `900` | Cache TTL for news responses |
| `FINANCIALS_CACHE_TTL_SECONDS` | `3600` | Cache TTL for financials responses |
| `DEFAULT_HISTORY_PERIOD` | `1mo` | Default history period |
| `DEFAULT_HISTORY_INTERVAL` | `1d` | Default history interval |
| `DEFAULT_NEWS_LIMIT` | `10` | Default number of news items |
| `MAX_NEWS_LIMIT` | `20` | Maximum allowed news items |
| `UPSTREAM_SOURCE_NAME` | `Yahoo Finance` | Upstream source name in response metadata |
| `UPSTREAM_ADAPTER_NAME` | `yfinance` | Adapter name shown in health metadata |
| `DEPLOYMENT_TARGET` | `Vercel Serverless` | Deployment target label in health responses |

## Deployment

The repository already includes `vercel.json`, which routes all requests to `api/index.py` using the Vercel Python runtime.

## Notes

- All implemented API routes are read-only `GET` endpoints.
- There is no authentication layer in the current implementation.
- Caching and rate limiting are process-local and in-memory.
