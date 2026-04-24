# Module 4 FastAPI Architecture

The implementation follows the `module4_fastapi_architecture.svg` flow:

`RapidAPI consumer -> Vercel -> FastAPI app -> /v1/finance router -> yfinance service + TTL cache -> Yahoo Finance`

Key decisions:

- `api/index.py` is the single ASGI entrypoint for Vercel.
- `routers/finance.py` owns the four public endpoints:
  - `GET /v1/finance/quote/{ticker}`
  - `GET /v1/finance/history/{ticker}`
  - `GET /v1/finance/news/{ticker}`
  - `GET /v1/finance/financials/{ticker}`
- `services/yfinance_service.py` is the only upstream integration layer.
- `core/cache.py` keeps a process-local TTL cache to reduce Yahoo calls.
- `core/envelope.py` enforces the shared response envelope:
  - success payloads: `{ success, data, meta }`
  - error payloads: `{ success, data: null, meta, error }`
- `api/index.py` adds CORS, request IDs, and rate-limit headers to make the API usable behind RapidAPI.

## Folder Directory

```text
financial-api/
|-- ARCHITECTURE.md
|-- API_Architecture_Report (1).docx
|-- module4_fastapi_architecture.svg
|-- requirements.txt
|-- vercel.json
|-- api/
|   |-- __init__.py
|   `-- index.py
|-- core/
|   |-- __init__.py
|   |-- cache.py
|   |-- config.py
|   |-- envelope.py
|   `-- rate_limit.py
|-- models/
|   |-- __init__.py
|   `-- responses.py
|-- routers/
|   |-- __init__.py
|   `-- finance.py
`-- services/
    |-- __init__.py
    `-- yfinance_service.py
```
