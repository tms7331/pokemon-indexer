from __future__ import annotations

import argparse
from textwrap import dedent

from .connectors.courtyard import live_market_ingest_note as courtyard_live_market_ingest_note
from .connectors.courtyard import sync_market as sync_courtyard_market
from .connectors.ebay import live_market_ingest_note, sync_market
from .connectors.pokemon_tcg import sync_tracked_catalog
from .connectors.reddit import sentiment_ingest_note, sync_sentiment
from .connectors.base import SOURCE_CAPABILITIES
from .db import connection_ctx, init_db
from .inspect_ebay import build_ebay_report
from .repository import Repository
from .seed import seed_demo_data, seed_reference_data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="pokemon-index",
        description="Manual CLI helpers for the Pokemon price index proof of concept.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    subparsers.add_parser("init-db", help="Create the SQLite schema.")
    subparsers.add_parser("seed-demo", help="Seed the demo proof-of-concept dataset.")
    subparsers.add_parser("refresh-demo", help="Initialize the DB and seed demo data.")
    subparsers.add_parser("capabilities", help="Print source capability notes.")
    subparsers.add_parser("sync-pokemon-tcg", help="Sync tracked catalog metadata from the public Pokemon TCG API.")
    sync_sentiment_parser = subparsers.add_parser("sync-sentiment", help="Sync Reddit sentiment and derived listing staleness.")
    sync_sentiment_parser.add_argument("--limit-per-query", type=int, default=10)
    sync_ebay_parser = subparsers.add_parser("sync-ebay", help="Sync live eBay market data through Browserbase.")
    sync_ebay_parser.add_argument("--offset", type=int, default=0)
    sync_ebay_parser.add_argument("--max-instruments", type=int, default=5)
    sync_ebay_parser.add_argument("--max-results-per-mode", type=int, default=8)
    sync_courtyard_parser = subparsers.add_parser("sync-courtyard", help="Sync live Courtyard market data through Browserbase.")
    sync_courtyard_parser.add_argument("--offset", type=int, default=0)
    sync_courtyard_parser.add_argument("--max-instruments", type=int, default=5)
    sync_courtyard_parser.add_argument("--max-results-per-query", type=int, default=12)
    subparsers.add_parser("reset-ebay", help="Delete all eBay-derived rows from listings, trades, review items, and ingest runs.")
    subparsers.add_parser("reset-courtyard", help="Delete all Courtyard-derived rows from listings, trades, review items, and ingest runs.")
    subparsers.add_parser("reset-sentiment", help="Delete Reddit raw posts and derived sentiment metrics/runs.")
    subparsers.add_parser("inspect-ebay", help="Dump the current eBay data in human-readable tables.")
    subparsers.add_parser("ebay-note", help="Print the current eBay live-ingest status note.")
    subparsers.add_parser("courtyard-note", help="Print the current Courtyard live-ingest status note.")
    subparsers.add_parser("sentiment-note", help="Print the current sentiment ingest status note.")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "init-db":
        init_db()
        print("Initialized database schema.")
        return

    if args.command == "seed-demo":
        init_db()
        with connection_ctx() as connection:
            seed_demo_data(Repository(connection))
        print("Seeded demo dataset.")
        return

    if args.command == "refresh-demo":
        init_db()
        with connection_ctx() as connection:
            seed_demo_data(Repository(connection))
        print("Database is ready with the demo dataset.")
        return

    if args.command == "capabilities":
        print(
            dedent(
                "\n".join(
                    f"- {cap.source}: catalog={cap.supports_catalog}, listings={cap.supports_listings}, "
                    f"trades={cap.supports_trades}, bids={cap.supports_bids} :: {cap.notes}"
                    for cap in SOURCE_CAPABILITIES
                )
            )
        )
        return

    if args.command == "sync-pokemon-tcg":
        init_db()
        try:
            with connection_ctx() as connection:
                repository = Repository(connection)
                seed_reference_data(repository)
                result = sync_tracked_catalog(repository)
        except Exception as exc:
            parser.exit(1, f"Pokemon TCG sync failed: {exc}\n")
        print(f"Synced {result.items_written}/{result.items_seen} tracked cards from Pokemon TCG API.")
        return

    if args.command == "sync-sentiment":
        init_db()
        try:
            with connection_ctx() as connection:
                repository = Repository(connection)
                seed_reference_data(repository)
                result = sync_sentiment(repository, limit_per_query=args.limit_per_query)
        except Exception as exc:
            parser.exit(1, f"Sentiment sync failed: {exc}\n")
        print(
            "Synced sentiment for "
            f"{result.cards_seen} cards: "
            f"{result.posts_written} reddit raw posts, "
            f"{result.metrics_written} metrics written."
        )
        return

    if args.command == "sync-ebay":
        init_db()
        try:
            with connection_ctx() as connection:
                repository = Repository(connection)
                seed_reference_data(repository)
                result = sync_market(
                    repository,
                    offset=args.offset,
                    max_instruments=args.max_instruments,
                    max_results_per_mode=args.max_results_per_mode,
                )
        except Exception as exc:
            parser.exit(1, f"eBay sync failed: {exc}\n")
        print(
            "Synced eBay market data for "
            f"{result.instrument_count} instruments: "
            f"{result.items_written} writes, {result.ambiguous_count} ambiguous, "
            f"{result.deactivated_count} deactivated, {result.items_seen} rows seen."
        )
        return

    if args.command == "sync-courtyard":
        init_db()
        try:
            with connection_ctx() as connection:
                repository = Repository(connection)
                seed_reference_data(repository)
                result = sync_courtyard_market(
                    repository,
                    offset=args.offset,
                    max_instruments=args.max_instruments,
                    max_results_per_query=args.max_results_per_query,
                )
        except Exception as exc:
            parser.exit(1, f"Courtyard sync failed: {exc}\n")
        print(
            "Synced Courtyard market data for "
            f"{result.instrument_count} instruments: "
            f"{result.items_written} writes, {result.ambiguous_count} ambiguous, "
            f"{result.deactivated_count} deactivated, {result.items_seen} rows seen."
        )
        return

    if args.command == "reset-ebay":
        init_db()
        with connection_ctx() as connection:
            repository = Repository(connection)
            counts = repository.clear_source_data("ebay")
        print(
            "Deleted eBay data: "
            f"{counts['raw_listing_count']} raw rows, "
            f"{counts['listing_count']} listings, "
            f"{counts['listing_observation_count']} listing observations, "
            f"{counts['trade_count']} trades, "
            f"{counts['ambiguous_count']} ambiguous matches, "
            f"{counts['run_count']} ingest runs."
        )
        return

    if args.command == "reset-courtyard":
        init_db()
        with connection_ctx() as connection:
            repository = Repository(connection)
            counts = repository.clear_source_data("courtyard")
        print(
            "Deleted Courtyard data: "
            f"{counts['raw_listing_count']} raw rows, "
            f"{counts['listing_count']} listings, "
            f"{counts['listing_observation_count']} listing observations, "
            f"{counts['trade_count']} trades, "
            f"{counts['ambiguous_count']} ambiguous matches, "
            f"{counts['run_count']} ingest runs."
        )
        return

    if args.command == "reset-sentiment":
        init_db()
        with connection_ctx() as connection:
            repository = Repository(connection)
            reddit_counts = repository.clear_sentiment_source_data("reddit")
            listing_counts = repository.clear_sentiment_source_data("listing_staleness")
            google_counts = repository.clear_sentiment_source_data("google_trends")
        print(
            "Deleted sentiment data: "
            f"{reddit_counts['raw_post_count']} reddit raw posts, "
            f"{reddit_counts['sentiment_count'] + listing_counts['sentiment_count'] + google_counts['sentiment_count']} metrics, "
            f"{reddit_counts['run_count'] + listing_counts['run_count'] + google_counts['run_count']} ingest runs."
        )
        return

    if args.command == "inspect-ebay":
        init_db()
        with connection_ctx() as connection:
            repository = Repository(connection)
            print(build_ebay_report(repository))
        return

    if args.command == "ebay-note":
        print(live_market_ingest_note())
        return

    if args.command == "courtyard-note":
        print(courtyard_live_market_ingest_note())
        return

    if args.command == "sentiment-note":
        print(sentiment_ingest_note())
        return

    parser.error(f"Unknown command: {args.command}")


if __name__ == "__main__":
    main()
