from __future__ import annotations

import sqlite3
import unittest

from app.db import SCHEMA_STATEMENTS
from app.repository import Repository
from app.seed import seed_demo_data


def build_repository() -> Repository:
    connection = sqlite3.connect(":memory:")
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    for statement in SCHEMA_STATEMENTS:
        connection.execute(statement)
    repository = Repository(connection)
    seed_demo_data(repository)
    return repository


class RepositoryTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.repository = build_repository()

    def tearDown(self) -> None:
        self.repository.connection.close()

    def test_search_returns_observed_instruments(self) -> None:
        results = self.repository.search_instruments("charizard")
        self.assertTrue(results)
        self.assertTrue(any("PSA" in result["label"] for result in results))
        self.assertTrue(all(result["id"] for result in results))

    def test_search_excludes_unobserved_reference_instruments(self) -> None:
        results = self.repository.search_instruments("shining mewtwo")
        self.assertEqual(results, [])

    def test_market_summary_has_bid_and_ask(self) -> None:
        instrument = self.repository.search_instruments("neo genesis")[0]
        summary = self.repository.get_market_summary(instrument["id"])
        self.assertIsNotNone(summary)
        assert summary is not None
        self.assertGreater(summary["best_ask"], summary["best_bid"])
        self.assertEqual(summary["ask_count"], 2)
        self.assertEqual(summary["bid_count"], 2)

    def test_order_book_groups_price_levels(self) -> None:
        instrument = self.repository.search_instruments("umbreon")[0]
        order_book = self.repository.get_order_book(instrument["id"])
        self.assertIsNotNone(order_book)
        assert order_book is not None
        self.assertGreaterEqual(len(order_book["bids"]), 1)
        self.assertGreaterEqual(len(order_book["asks"]), 1)

    def test_active_listings_include_urls(self) -> None:
        instrument = self.repository.search_instruments("umbreon")[0]
        listings = self.repository.get_active_listings(instrument["id"])
        self.assertIsNotNone(listings)
        assert listings is not None
        self.assertGreaterEqual(len(listings), 1)
        self.assertTrue(listings[0]["url"])

    def test_clear_source_data_removes_raw_rows(self) -> None:
        run_id = self.repository.create_ingest_run(source="courtyard", run_type="market_sync")
        self.repository.add_courtyard_raw_listing(
            run_id=run_id,
            external_id="asset-1",
            query_text="Lugia PSA 9",
            source_url="https://courtyard.io/asset/asset-1",
            title="2021 Pokemon Celebrations #022 Lugia (PSA 9 MINT)",
            price=45.0,
            observed_at="2026-03-23T21:12:22+00:00",
            raw_payload={"query": "Lugia PSA 9"},
        )
        self.repository.finish_ingest_run(run_id=run_id, status="success", items_seen=1, items_written=0)
        counts = self.repository.clear_source_data("courtyard")
        self.assertEqual(counts["raw_listing_count"], 1)
        remaining = self.repository.connection.execute("SELECT COUNT(*) AS count FROM courtyard_raw_listings").fetchone()
        self.assertEqual(int(remaining["count"]), 0)

    def test_clear_sentiment_source_data_removes_reddit_rows(self) -> None:
        card_id = self.repository.search_instruments("umbreon")[0]["card_id"]
        run_id = self.repository.create_ingest_run(source="reddit", run_type="sentiment_sync")
        self.repository.add_reddit_raw_post(
            run_id=run_id,
            card_id=card_id,
            query_text='"Umbreon Gold Star" pokemon',
            external_id="post-1",
            subreddit="pokemoncards",
            title="Umbreon Gold Star is moving again",
            url="https://www.reddit.com/r/pokemoncards/comments/post-1",
            author="tester",
            score=10,
            num_comments=3,
            created_utc="2026-03-23T21:12:22+00:00",
            fetched_at="2026-03-23T21:13:22+00:00",
            raw_payload={"query": '"Umbreon Gold Star" pokemon'},
        )
        self.repository.add_sentiment(
            card_id=card_id,
            source="reddit",
            metric_name="mentions_7d",
            metric_value=1.0,
            observed_at="2026-03-23T21:13:22+00:00",
        )
        self.repository.finish_ingest_run(run_id=run_id, status="success", items_seen=1, items_written=2)
        before_count = self.repository.connection.execute(
            "SELECT COUNT(*) AS count FROM sentiment_points WHERE source = 'reddit'"
        ).fetchone()
        counts = self.repository.clear_sentiment_source_data("reddit")
        self.assertEqual(counts["raw_post_count"], 1)
        self.assertEqual(counts["sentiment_count"], int(before_count["count"]))
        remaining = self.repository.connection.execute("SELECT COUNT(*) AS count FROM reddit_raw_posts").fetchone()
        self.assertEqual(int(remaining["count"]), 0)

    def test_sentiment_is_card_level(self) -> None:
        instrument = self.repository.search_instruments("lugia")[0]
        sentiment = self.repository.get_card_sentiment(instrument["card_id"])
        self.assertIsNotNone(sentiment)
        assert sentiment is not None
        self.assertIn("card", sentiment)
        self.assertIsNotNone(sentiment["google_trends_score"])

    def test_review_resolution_closes_queue_item(self) -> None:
        review_items = self.repository.list_ambiguous_matches()
        self.assertGreaterEqual(len(review_items), 1)
        match = review_items[0]
        candidate = match["candidates"][0]
        result = self.repository.resolve_ambiguous_match(
            match_id=match["id"],
            card_id=candidate["id"],
            grade=match["observed_grade"] or 10,
        )
        self.assertIsNotNone(result)
        self.assertEqual(result["status"], "resolved")
        remaining = self.repository.list_ambiguous_matches()
        self.assertEqual(len(remaining), len(review_items) - 1)


if __name__ == "__main__":
    unittest.main()
