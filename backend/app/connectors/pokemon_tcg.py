from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..repository import Repository
from ..seed_data import TRACKED_CARDS


API_BASE_URL = "https://api.pokemontcg.io/v2/cards"


@dataclass(frozen=True)
class CatalogSyncResult:
    items_seen: int
    items_written: int
    matched_cards: list[str]


def sync_tracked_catalog(repository: Repository) -> CatalogSyncResult:
    run_id = repository.create_ingest_run(source="pokemon_tcg_api", run_type="catalog_sync")
    items_seen = 0
    items_written = 0
    matched_cards: list[str] = []
    try:
        for tracked_card in TRACKED_CARDS:
            items_seen += 1
            payload = fetch_card_payload(tracked_card.name, tracked_card.set_name, tracked_card.card_number)
            if payload is None:
                continue
            repository.upsert_card(
                slug=tracked_card.slug,
                name=tracked_card.name,
                set_name=tracked_card.set_name,
                card_number=tracked_card.card_number,
                variant=tracked_card.variant,
                image_url=payload["image_url"],
                tcg_api_id=payload["id"],
            )
            items_written += 1
            matched_cards.append(tracked_card.slug)
        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=items_seen,
            items_written=items_written,
        )
        return CatalogSyncResult(items_seen=items_seen, items_written=items_written, matched_cards=matched_cards)
    except Exception as exc:
        repository.finish_ingest_run(
            run_id=run_id,
            status="failed",
            items_seen=items_seen,
            items_written=items_written,
            error_text=str(exc),
        )
        raise


def fetch_card_payload(name: str, set_name: str, card_number: str) -> dict[str, str] | None:
    number_prefix = card_number.split("/")[0]
    query = f'name:"{name}" set.name:"{set_name}"'
    params = urlencode({"q": query, "pageSize": 12})
    request = Request(
        f"{API_BASE_URL}?{params}",
        headers={"User-Agent": "pokemon-index-poc/0.1"},
    )
    with urlopen(request, timeout=15) as response:
        payload = json.loads(response.read().decode("utf-8"))
    for card in payload.get("data", []):
        if card.get("name") != name:
            continue
        if card.get("set", {}).get("name") != set_name:
            continue
        card_number_value = str(card.get("number", ""))
        if card_number_value and card_number_value != number_prefix:
            continue
        return {
            "id": card["id"],
            "image_url": card.get("images", {}).get("small"),
        }
    return None
