from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlencode

from .browserbase import browserbase_page, env_flag
from ..normalization import validate_title_for_card
from ..repository import Repository, utc_now


PRICE_RE = re.compile(r"([0-9][0-9,]*(?:\.[0-9]{2})?)")
BID_COUNT_RE = re.compile(r"(\d+)\s+bids?", re.IGNORECASE)
ITEM_ID_RE = re.compile(r"/(\d{9,})(?:[/?]|$)")
SOLD_DATE_PATTERNS = [
    "sold %b %d, %Y",
    "ended %b %d, %Y",
    "sold %b-%d %H:%M",
]

@dataclass(frozen=True)
class RawEbayRow:
    external_id: str
    title: str
    url: str
    price: float
    listing_type: str
    observed_at: str
    bid_count: int | None = None
    sold_at: str | None = None
    raw_payload: dict[str, Any] | None = None


@dataclass(frozen=True)
class EbaySyncResult:
    items_seen: int
    items_written: int
    ambiguous_count: int
    deactivated_count: int
    instrument_count: int


def build_search_url(
    *,
    card_name: str,
    set_name: str,
    card_number: str,
    grade: int,
    mode: str,
) -> str:
    query = f"{card_name} {set_name} {card_number} PSA {grade}"
    params = {"_nkw": query, "rt": "nc"}
    if mode == "ask":
        params["LH_BIN"] = "1"
        params["LH_Auction"] = "0"
    elif mode == "auction":
        params["LH_Auction"] = "1"
    elif mode == "sold":
        params["LH_Sold"] = "1"
        params["LH_Complete"] = "1"
    else:
        raise ValueError(f"Unknown eBay search mode: {mode}")
    return f"https://www.ebay.com/sch/i.html?{urlencode(params)}"


def sync_market(
    repository: Repository,
    *,
    offset: int = 0,
    max_instruments: int = 5,
    max_results_per_mode: int = 8,
) -> EbaySyncResult:
    run_id = repository.create_ingest_run(source="ebay", run_type="market_sync")
    items_seen = 0
    items_written = 0
    ambiguous_count = 0
    deactivated_count = 0

    targets = repository.list_instruments()[offset : offset + max_instruments]
    if not targets:
        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=0,
            items_written=0,
        )
        return EbaySyncResult(0, 0, 0, 0, 0)

    try:
        with browserbase_page("ebay") as page:
            for target in targets:
                related_cards = repository.get_related_cards(target["card_id"])
                target_card = repository.get_card(target["card_id"])
                if target_card is None:
                    continue
                seen_active_ids: dict[str, list[str]] = {"ask": [], "auction": []}
                scrape_succeeded: dict[str, bool] = {"ask": False, "auction": False}

                for mode in ("ask", "auction", "sold"):
                    search_url = build_search_url(
                        card_name=target["name"],
                        set_name=target["set_name"],
                        card_number=target["card_number"],
                        grade=target["grade"],
                        mode=mode,
                    )
                    rows = scrape_search_results(page, search_url, mode=mode, max_results=max_results_per_mode)
                    if mode in scrape_succeeded:
                        scrape_succeeded[mode] = True
                    observed_at = utc_now()
                    for row in rows:
                        repository.add_ebay_raw_listing(
                            run_id=run_id,
                            external_id=row.external_id,
                            mode=mode,
                            listing_type=row.listing_type,
                            source_url=(row.raw_payload or {}).get("source_url", row.url),
                            canonical_url=row.url,
                            title=row.title,
                            price=row.price,
                            observed_at=row.observed_at,
                            bid_count=row.bid_count,
                            sold_at=row.sold_at,
                            raw_payload=row.raw_payload,
                        )
                        items_seen += 1
                        validation = validate_title_for_card(
                            title=row.title,
                            expected_grade=target["grade"],
                            target_card=target_card,
                            related_cards=related_cards,
                        )
                        if validation.ambiguous:
                            repository.add_ambiguous_match(
                                source="ebay",
                                external_id=row.external_id,
                                raw_title=row.title,
                                raw_url=row.url,
                                candidate_card_ids=validation.candidate_card_ids or [target["card_id"]],
                                observed_grade=target["grade"],
                                notes=validation.notes,
                            )
                            ambiguous_count += 1
                            continue
                        if not validation.matched:
                            continue

                        if mode == "sold":
                            repository.add_trade(
                                source="ebay",
                                external_id=row.external_id,
                                instrument_id=target["id"],
                                card_id=target["card_id"],
                                title=row.title,
                                url=row.url,
                                price=row.price,
                                sold_at=row.sold_at or observed_at,
                            )
                            items_written += 1
                            continue

                        listing_id = repository.upsert_listing(
                            source="ebay",
                            external_id=row.external_id,
                            instrument_id=target["id"],
                            card_id=target["card_id"],
                            title=row.title,
                            listing_type=row.listing_type,
                            url=row.url,
                            seller=None,
                            status="active",
                            first_seen_at=row.observed_at,
                            last_seen_at=row.observed_at,
                        )
                        repository.add_listing_observation(
                            listing_id=listing_id,
                            observed_at=row.observed_at,
                            price=row.price,
                            bid_count=row.bid_count,
                            is_active=True,
                            raw_payload=row.raw_payload,
                        )
                        seen_active_ids[row.listing_type].append(row.external_id)
                        items_written += 1

                if scrape_succeeded["ask"] and seen_active_ids["ask"]:
                    deactivated_count += repository.mark_missing_listings_inactive(
                        source="ebay",
                        instrument_id=target["id"],
                        listing_type="ask",
                        seen_external_ids=seen_active_ids["ask"],
                        observed_at=utc_now(),
                    )
                if scrape_succeeded["auction"] and seen_active_ids["auction"]:
                    deactivated_count += repository.mark_missing_listings_inactive(
                        source="ebay",
                        instrument_id=target["id"],
                        listing_type="auction",
                        seen_external_ids=seen_active_ids["auction"],
                        observed_at=utc_now(),
                    )
        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=items_seen,
            items_written=items_written,
        )
        return EbaySyncResult(
            items_seen=items_seen,
            items_written=items_written,
            ambiguous_count=ambiguous_count,
            deactivated_count=deactivated_count,
            instrument_count=len(targets),
        )
    except Exception as exc:
        repository.finish_ingest_run(
            run_id=run_id,
            status="failed",
            items_seen=items_seen,
            items_written=items_written,
            error_text=str(exc),
        )
        raise


def live_market_ingest_note() -> str:
    return (
        "Live eBay ingest is Browserbase-ready. Install browser extras with `uv sync --extra browser`, "
        "set BROWSERBASE_API_KEY and optionally BROWSERBASE_PROJECT_ID, then run `pokemon-index sync-ebay`. "
        "On the free plan, leave BROWSERBASE_USE_PROXIES unset or set it to 0."
    )

def scrape_search_results(page: Any, search_url: str, *, mode: str, max_results: int) -> list[RawEbayRow]:
    page.goto(search_url, wait_until="domcontentloaded")
    page.wait_for_timeout(2_500)
    title = page.title()
    if "Pardon Our Interruption" in title:
        raise RuntimeError("eBay returned an anti-bot interruption page. Use Browserbase with stealth enabled.")
    raw_rows = page.evaluate(
        """
        ({ maxResults }) => {
          const cleanText = (value) => value.replace(/Opens in a new window or tab/g, '').trim();
          const extractLine = (text, matcher) => {
            for (const line of text.split('\\n').map((value) => value.trim()).filter(Boolean)) {
              if (matcher.test(line)) {
                return line;
              }
            }
            return '';
          };
          const titleFromCard = (item) => {
            const textCandidates = Array.from(item.querySelectorAll('a[href*="/itm/"], [role="heading"], h3'))
              .map((node) => cleanText(node.textContent || ''))
              .filter(Boolean)
              .sort((left, right) => right.length - left.length);
            return textCandidates[0] || '';
          };
          return Array.from(document.querySelectorAll('.srp-results li.s-card, li.s-item'))
            .slice(0, maxResults)
            .map((item) => {
              const text = item.innerText || '';
              const itemLinks = Array.from(item.querySelectorAll('a[href*="/itm/"]'))
                .map((node) => node.href)
                .filter(Boolean);
              return {
                title: titleFromCard(item),
                url: itemLinks[0] || '',
                price_text: extractLine(text, /[$]/),
                bids_text: extractLine(text, /\bbids?\b/i),
                sold_text: extractLine(text, /\b(sold|ended)\b/i),
                full_text: text.slice(0, 1200),
              };
            })
            .filter((item) => item.title && item.url && item.price_text);
        }
        """,
        {"maxResults": max_results},
    )
    observed_at = utc_now()
    rows: list[RawEbayRow] = []
    for raw_row in raw_rows:
        external_id = extract_item_id(raw_row["url"])
        price = parse_price(raw_row["price_text"])
        if external_id is None or price is None:
            continue
        sold_at = parse_sold_at(raw_row.get("sold_text", ""), observed_at) if mode == "sold" else None
        canonical_url = canonical_item_url(external_id)
        raw_payload = dict(raw_row)
        raw_payload["search_url"] = search_url
        raw_payload["source_url"] = raw_row["url"]
        raw_payload["canonical_url"] = canonical_url
        rows.append(
            RawEbayRow(
                external_id=external_id,
                title=raw_row["title"],
                url=canonical_url,
                price=price,
                listing_type="auction" if mode == "auction" else "ask",
                observed_at=observed_at,
                bid_count=parse_bid_count(raw_row.get("bids_text", "")),
                sold_at=sold_at,
                raw_payload=raw_payload,
            )
        )
    return rows


def parse_price(price_text: str) -> float | None:
    match = PRICE_RE.search(price_text.replace(",", ""))
    if match is None:
        return None
    return round(float(match.group(1)), 2)


def parse_bid_count(value: str) -> int | None:
    match = BID_COUNT_RE.search(value or "")
    if match is None:
        return None
    return int(match.group(1))


def parse_sold_at(value: str, fallback: str) -> str:
    normalized = " ".join(value.strip().split()).lower()
    if not normalized:
        return fallback
    for pattern in SOLD_DATE_PATTERNS:
        try:
            parsed = datetime.strptime(normalized, pattern)
            if parsed.year == 1900:
                parsed = parsed.replace(year=datetime.now(tz=timezone.utc).year)
            return parsed.replace(tzinfo=timezone.utc).isoformat()
        except ValueError:
            continue
    return fallback


def extract_item_id(url: str) -> str | None:
    match = ITEM_ID_RE.search(url)
    if match is None:
        return None
    return match.group(1)


def canonical_item_url(external_id: str) -> str:
    return f"https://www.ebay.com/itm/{external_id}"
