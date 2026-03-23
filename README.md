# Pokemon Index POC

Local proof-of-concept app for tracking `PSA`-graded Pokemon singles, market liquidity, and card-level sentiment.

## Stack
- `FastAPI` + `sqlite3`
- `Next.js` App Router + TypeScript
- Optional seeded demo dataset for the tracked top-card subset

## What works now
- canonical card + instrument schema in SQLite
- source-specific raw staging tables for live marketplace ingests
- seeded tracked subset and observed instruments
- market summary, order book, trade history, and sentiment endpoints
- Next.js dashboard with combined instrument search
- manual ambiguous-match review page
- source capability notes for hard integrations

## Backend
```bash
cd backend
uv sync
uv run uvicorn app.main:app --reload
```

The backend now defaults to reference cards plus whatever live market data is already in SQLite. It does not inject fake market rows unless you opt into demo mode.

For explicit demo mode:
```bash
cd backend
uv run pokemon-index refresh-demo
SEED_DEMO_DATA=1 uv run uvicorn app.main:app --reload
```

To enable the Browserbase-backed eBay sync path:
```bash
cd backend
uv sync --extra browser
BROWSERBASE_API_KEY=... BROWSERBASE_PROJECT_ID=... uv run pokemon-index sync-ebay
```

To try the Browserbase-backed Courtyard sync path:
```bash
cd backend
uv sync --extra browser
BROWSERBASE_API_KEY=... BROWSERBASE_PROJECT_ID=... uv run pokemon-index sync-courtyard
```

To populate proof-of-concept sentiment data:
```bash
cd backend
uv run pokemon-index sync-sentiment
```

## Frontend
```bash
cd frontend
npm install
NEXT_PUBLIC_API_BASE_URL=http://localhost:8000 npm run dev
```

## Tests
```bash
cd backend
python3 -m unittest discover -s tests
```

## Notes
- v1 is `English-only`, `PSA-only`, `singles-only`
- visible list/sale price only
- active auction bids appear on the bid side only if a bid exists
- dropdown shows observed instruments only
- live source ingests now write into source-specific raw tables first, then normalize into shared market tables
- sentiment sync is Reddit-first for the POC, plus derived listing-staleness metrics
- live catalog sync is implemented through Pokemon TCG API
- live eBay sync is Browserbase-ready but still depends on Browserbase credentials
