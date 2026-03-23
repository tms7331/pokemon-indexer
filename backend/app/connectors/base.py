from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceCapability:
    source: str
    supports_catalog: bool
    supports_listings: bool
    supports_trades: bool
    supports_bids: bool
    notes: str


SOURCE_CAPABILITIES = [
    SourceCapability(
        source="pokemon_tcg_api",
        supports_catalog=True,
        supports_listings=False,
        supports_trades=False,
        supports_bids=False,
        notes="Public card metadata source used to seed canonical cards.",
    ),
    SourceCapability(
        source="tcgplayer",
        supports_catalog=True,
        supports_listings=False,
        supports_trades=False,
        supports_bids=False,
        notes="Useful for catalog and pricing enrichment, but access is gated by API credentials.",
    ),
    SourceCapability(
        source="ebay",
        supports_catalog=False,
        supports_listings=True,
        supports_trades=True,
        supports_bids=True,
        notes="Primary v1 market source. Auctions map to bid-side when current bids exist.",
    ),
    SourceCapability(
        source="walmart",
        supports_catalog=False,
        supports_listings=True,
        supports_trades=False,
        supports_bids=False,
        notes="Ask-side source only; requires scraping.",
    ),
    SourceCapability(
        source="courtyard",
        supports_catalog=False,
        supports_listings=True,
        supports_trades=False,
        supports_bids=False,
        notes="Collectibles-native ask source; scraping access still needed.",
    ),
    SourceCapability(
        source="collector_crypt",
        supports_catalog=False,
        supports_listings=True,
        supports_trades=False,
        supports_bids=False,
        notes="Niche storefront source; scraping access still needed.",
    ),
    SourceCapability(
        source="reddit",
        supports_catalog=False,
        supports_listings=False,
        supports_trades=False,
        supports_bids=False,
        notes="Sentiment source for recent discussion volume and engagement.",
    ),
    SourceCapability(
        source="listing_staleness",
        supports_catalog=False,
        supports_listings=False,
        supports_trades=False,
        supports_bids=False,
        notes="Derived internal sentiment/liquidity metric based on active ask age.",
    ),
]
