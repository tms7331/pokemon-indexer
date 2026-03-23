from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlencode, urlparse

from .browserbase import browserbase_page
from ..normalization import validate_title_for_card
from ..repository import Repository, utc_now


PRICE_RE = re.compile(r"\$([0-9][0-9,]*(?:\.[0-9]{2})?)")
ASSET_ID_RE = re.compile(r"/asset/([0-9a-f]{32,})")


@dataclass(frozen=True)
class RawCourtyardRow:
    external_id: str
    title: str
    url: str
    price: float
    observed_at: str
    raw_payload: dict[str, str]


@dataclass(frozen=True)
class CourtyardSyncResult:
    items_seen: int
    items_written: int
    ambiguous_count: int
    deactivated_count: int
    instrument_count: int


def build_search_queries(*, card_name: str, set_name: str, card_number: str, grade: int, variant: str) -> list[str]:
    queries = [
        f"{card_name} {set_name} {card_number} PSA {grade}",
        f"{card_name} {card_number} PSA {grade}",
        f"{card_name} {set_name} PSA {grade}",
        f"{card_name} PSA {grade}",
    ]
    if variant != "standard":
        queries.insert(0, f"{card_name} {variant} {set_name} {card_number} PSA {grade}")

    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        normalized = " ".join(query.split())
        if normalized not in seen:
            deduped.append(normalized)
            seen.add(normalized)
    return deduped


def build_search_url(query: str) -> str:
    params = urlencode(
        {
            "marketplace_prod_recently_listed[query]": query,
            "marketplace_prod_recently_listed[refinementList][metadata.Category][0]": "Pokémon",
        }
    )
    return f"https://courtyard.io/marketplace?{params}"


def sync_market(
    repository: Repository,
    *,
    offset: int = 0,
    max_instruments: int = 5,
    max_results_per_query: int = 12,
) -> CourtyardSyncResult:
    run_id = repository.create_ingest_run(source="courtyard", run_type="market_sync")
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
        return CourtyardSyncResult(0, 0, 0, 0, 0)

    try:
        with browserbase_page("courtyard") as page:
            for target in targets:
                target_card = repository.get_card(target["card_id"])
                if target_card is None:
                    continue
                related_cards = repository.get_related_cards(target["card_id"])
                search_queries = build_search_queries(
                    card_name=target["name"],
                    set_name=target["set_name"],
                    card_number=target["card_number"],
                    grade=target["grade"],
                    variant=target["variant"],
                )
                seen_active_ids: list[str] = []
                seen_raw_ids: set[str] = set()
                query_succeeded = False

                for query in search_queries:
                    search_url = build_search_url(query)
                    rows = scrape_search_results(
                        page,
                        search_url,
                        max_results=max_results_per_query,
                        query=query,
                    )
                    if rows:
                        query_succeeded = True
                    for row in rows:
                        if row.external_id in seen_raw_ids:
                            continue
                        seen_raw_ids.add(row.external_id)
                        repository.add_courtyard_raw_listing(
                            run_id=run_id,
                            external_id=row.external_id,
                            query_text=row.raw_payload.get("query", query) if row.raw_payload else query,
                            source_url=row.url,
                            title=row.title,
                            price=row.price,
                            observed_at=row.observed_at,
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
                                source="courtyard",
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

                        listing_id = repository.upsert_listing(
                            source="courtyard",
                            external_id=row.external_id,
                            instrument_id=target["id"],
                            card_id=target["card_id"],
                            title=row.title,
                            listing_type="ask",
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
                            is_active=True,
                            raw_payload=row.raw_payload,
                        )
                        seen_active_ids.append(row.external_id)
                        items_written += 1

                if query_succeeded and seen_active_ids:
                    deactivated_count += repository.mark_missing_listings_inactive(
                        source="courtyard",
                        instrument_id=target["id"],
                        listing_type="ask",
                        seen_external_ids=seen_active_ids,
                        observed_at=utc_now(),
                    )

        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=items_seen,
            items_written=items_written,
        )
        return CourtyardSyncResult(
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


def scrape_search_results(page: object, search_url: str, *, max_results: int, query: str) -> list[RawCourtyardRow]:
    page.goto(search_url, wait_until="domcontentloaded")
    page.wait_for_timeout(6_000)
    raw_rows = page.evaluate(
        """
        ({ maxResults }) => {
          const cleanText = (value) => value.replace(/\\s+/g, ' ').trim();
          const rows = [];
          const seen = new Set();
          for (const anchor of document.querySelectorAll('a[href^="/asset/"], a[href*="/asset/"]')) {
            const href = anchor.href || '';
            if (!href || seen.has(href)) {
              continue;
            }
            seen.add(href);
            const text = cleanText(anchor.textContent || anchor.innerText || '');
            const card = anchor.closest('article, li, section, div');
            const cardText = cleanText((card && card.innerText) || text);
            const payloadText = cardText || text;
            if (!payloadText || !payloadText.includes('$')) {
              continue;
            }
            rows.push({
              href,
              text: payloadText.slice(0, 800),
            });
            if (rows.length >= maxResults) {
              break;
            }
          }
          return rows;
        }
        """,
        {"maxResults": max_results},
    )
    return parse_marketplace_rows(raw_rows, observed_at=utc_now(), query=query, search_url=search_url)


def parse_marketplace_rows(
    raw_rows: list[dict[str, str]],
    *,
    observed_at: str,
    query: str,
    search_url: str = "",
) -> list[RawCourtyardRow]:
    rows: list[RawCourtyardRow] = []
    seen_ids: set[str] = set()
    for raw_row in raw_rows:
        href = raw_row.get("href", "")
        text = " ".join(raw_row.get("text", "").split())
        external_id = extract_asset_id(href)
        price = parse_price(text)
        title = strip_price_suffix(text)
        if external_id is None or price is None or not title:
            continue
        if external_id in seen_ids:
            continue
        seen_ids.add(external_id)
        rows.append(
            RawCourtyardRow(
                external_id=external_id,
                title=title,
                url=href,
                price=price,
                observed_at=observed_at,
                raw_payload={
                    "query": query,
                    "search_url": search_url,
                    "source_url": href,
                    "raw_text": text,
                },
            )
        )
    return rows


def parse_price(value: str) -> float | None:
    matches = PRICE_RE.findall(value)
    if not matches:
        return None
    return round(float(matches[-1].replace(",", "")), 2)


def strip_price_suffix(value: str) -> str:
    matches = list(PRICE_RE.finditer(value))
    if not matches:
        return value.strip()
    return value[: matches[-1].start()].strip(" -|")


def extract_asset_id(url: str) -> str | None:
    match = ASSET_ID_RE.search(urlparse(url).path)
    if match is None:
        return None
    return match.group(1)


def live_market_ingest_note() -> str:
    return (
        "Live Courtyard ingest is Browserbase-ready. Run `pokemon-index sync-courtyard` to harvest "
        "active ask-side listings from the public Pokemon marketplace. No native bid or trade history is exposed."
    )
