# Courtyard integration note

## Current status
Browserbase-backed ask-side connector is now implemented for the public Pokemon marketplace.

## What is implemented
- Public marketplace scraping through Browserbase + Playwright.
- Pokemon category search URLs with persisted query state.
- Active listing writes into `source_listings` and `listing_observations` as ask-side liquidity.
- Ambiguous titles route into the shared review queue instead of auto-linking.

## What is still missing
- No native bid or trade history path.
- Search quality still depends on Courtyard marketplace query behavior, so low-confidence titles may remain sparse or noisy.
- The connector currently uses title parsing only; there is no source-specific structured card metadata path yet.

## Recommended next step
- Run a small live sync against a handful of tracked instruments and inspect the written rows.
- If coverage is acceptable, expand the tracked subset and then move on to another ask-side source.
