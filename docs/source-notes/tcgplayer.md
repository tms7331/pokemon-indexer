# TCGplayer integration note

## Current status
Not wired into the live ingestion path yet.

## Why it is deferred
- TCGplayer access is gated behind authenticated API flows and a usable application setup.
- The proof of concept already has a cleaner first path with Pokemon TCG API for canonical metadata and eBay for market data.
- Until credentials are available, TCGplayer work would mostly be speculative interface code.

## Recommended next step
- Obtain TCGplayer API credentials.
- Decide whether TCGplayer should be treated as a catalog source, pricing enrichment source, or both.
- Add a fixture-backed connector first before turning on live ingestion.
