from __future__ import annotations

from .repository import Repository, iso_days_ago, utc_now
from .seed_data import OBSERVED_INSTRUMENTS, TRACKED_CARDS


def seed_reference_data(repository: Repository) -> dict[str, int]:
    card_ids_by_slug: dict[str, int] = {}
    for card in TRACKED_CARDS:
        card_id = repository.upsert_card(
            slug=card.slug,
            name=card.name,
            set_name=card.set_name,
            card_number=card.card_number,
            variant=card.variant,
        )
        repository.upsert_alias(card_id=card_id, alias=card.name)
        repository.upsert_alias(card_id=card_id, alias=f"{card.name} {card.set_name}")
        card_ids_by_slug[card.slug] = card_id

    for observed in OBSERVED_INSTRUMENTS:
        card_id = card_ids_by_slug[observed["card_slug"]]
        repository.upsert_instrument(card_id=card_id, grader="PSA", grade=observed["grade"])
    return card_ids_by_slug


def seed_demo_market_data(repository: Repository, *, card_ids_by_slug: dict[str, int] | None = None) -> None:
    if repository.count_listings() > 0 or repository.count_trades() > 0:
        return

    if card_ids_by_slug is None:
        card_ids_by_slug = seed_reference_data(repository)

    for index, observed in enumerate(OBSERVED_INSTRUMENTS, start=1):
        card_id = card_ids_by_slug[observed["card_slug"]]
        instrument_id = repository.upsert_instrument(card_id=card_id, grader="PSA", grade=observed["grade"])
        base_price = float(observed["base_price"])
        card_slug = observed["card_slug"]
        ask_prices = [round(base_price * 1.03, 2), round(base_price * 1.07, 2)]
        bid_prices = [round(base_price * 0.91, 2), round(base_price * 0.94, 2)]
        trade_prices = [round(base_price * 0.89, 2), round(base_price * 0.95, 2), round(base_price, 2)]

        for ask_index, ask_price in enumerate(ask_prices, start=1):
            listing_id = repository.upsert_listing(
                source="ebay",
                external_id=f"{card_slug}-ask-{ask_index}",
                instrument_id=instrument_id,
                card_id=card_id,
                title=f"{card_slug.replace('-', ' ').title()} PSA {observed['grade']} buy it now",
                listing_type="ask",
                url=f"https://www.ebay.com/itm/{card_slug}-ask-{ask_index}",
                seller=f"seller_{ask_index}",
                status="active",
                first_seen_at=iso_days_ago(14 - ask_index),
                last_seen_at=utc_now(),
            )
            repository.add_listing_observation(
                listing_id=listing_id,
                observed_at=utc_now(),
                price=ask_price,
                is_active=True,
                raw_payload={"source": "demo-seed", "type": "ask"},
            )

        for bid_index, bid_price in enumerate(bid_prices, start=1):
            listing_id = repository.upsert_listing(
                source="ebay",
                external_id=f"{card_slug}-auction-{bid_index}",
                instrument_id=instrument_id,
                card_id=card_id,
                title=f"{card_slug.replace('-', ' ').title()} PSA {observed['grade']} auction",
                listing_type="auction",
                url=f"https://www.ebay.com/itm/{card_slug}-auction-{bid_index}",
                seller=f"auction_house_{bid_index}",
                status="active",
                first_seen_at=iso_days_ago(7 - bid_index),
                last_seen_at=utc_now(),
            )
            repository.add_listing_observation(
                listing_id=listing_id,
                observed_at=utc_now(),
                price=bid_price,
                bid_count=2 + bid_index,
                is_active=True,
                raw_payload={"source": "demo-seed", "type": "auction"},
            )

        for trade_index, trade_price in enumerate(trade_prices, start=1):
            repository.add_trade(
                source="ebay",
                external_id=f"{card_slug}-trade-{trade_index}",
                instrument_id=instrument_id,
                card_id=card_id,
                title=f"{card_slug.replace('-', ' ').title()} PSA {observed['grade']} sold",
                url=f"https://www.ebay.com/itm/{card_slug}-trade-{trade_index}",
                price=trade_price,
                sold_at=iso_days_ago(10 - trade_index),
            )

        repository.add_sentiment(
            card_id=card_id,
            source="reddit",
            metric_name="mentions_7d",
            metric_value=18 + index * 3,
            observed_at=utc_now(),
            context={"window_days": 7},
        )
        repository.add_sentiment(
            card_id=card_id,
            source="reddit",
            metric_name="score_7d",
            metric_value=82 + index * 4,
            observed_at=utc_now(),
            context={"window_days": 7},
        )
        repository.add_sentiment(
            card_id=card_id,
            source="google_trends",
            metric_name="interest",
            metric_value=min(100, 42 + index * 4),
            observed_at=utc_now(),
        )
        repository.add_sentiment(
            card_id=card_id,
            source="listing_staleness",
            metric_name="avg_listing_age_days",
            metric_value=round(2.5 + index * 0.8, 1),
            observed_at=utc_now(),
        )
        repository.add_sentiment(
            card_id=card_id,
            source="listing_staleness",
            metric_name="stale_listing_ratio",
            metric_value=min(0.95, round(0.08 * index, 2)),
            observed_at=utc_now(),
        )

    if repository.list_ambiguous_matches():
        return

    repository.add_ambiguous_match(
        source="ebay",
        external_id="amb-1",
        raw_title="1999 Pokemon Charizard PSA 10 Shadowless? Base Set Holo",
        raw_url="https://www.ebay.com/itm/amb-1",
        candidate_card_ids=[
            card_ids_by_slug["charizard-base-set-4-102"],
            card_ids_by_slug["shadowless-charizard-base-set-4-102"],
        ],
        observed_grade=10,
        notes="Title mentions Base Set and Shadowless; left unresolved on purpose for review queue.",
    )
    repository.add_ambiguous_match(
        source="courtyard",
        external_id="amb-2",
        raw_title="Neo Lugia PSA 10 holo 1st edition style listing",
        raw_url="https://www.courtyard.io/items/amb-2",
        candidate_card_ids=[card_ids_by_slug["lugia-neo-genesis-9-111"]],
        observed_grade=10,
        notes="Needs source-specific parser to distinguish standard vs edition-specific variants.",
    )


def seed_demo_data(repository: Repository) -> None:
    card_ids_by_slug = seed_reference_data(repository)
    seed_demo_market_data(repository, card_ids_by_slug=card_ids_by_slug)
