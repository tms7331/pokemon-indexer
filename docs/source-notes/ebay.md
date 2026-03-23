# eBay integration note

## Current status
The proof of concept still ships with seeded eBay-like market data for the default demo mode, but the repo now includes a Browserbase-ready live eBay sync command.

## What is implemented
- `pokemon-index sync-ebay` runs a Browserbase-backed Playwright session.
- Active buy-it-now rows write into `source_listings` and `listing_observations` as ask-side liquidity.
- Active auction rows write into `source_listings` as auction-side liquidity; the UI only treats them as bid-side when bids exist.
- Completed sold rows write into `trades`.
- Ambiguous titles route into the review queue instead of auto-linking.

## What is still missing
- A verified production selector set against real Browserbase sessions.
- Better sold-date parsing and richer price text handling for odd listing formats.
- A non-demo workflow for clearing or archiving stale seeded market rows when switching an existing database into live mode.
