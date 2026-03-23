from __future__ import annotations

import json
import sqlite3
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from typing import Any


def utc_now() -> str:
    return datetime.now(tz=timezone.utc).replace(microsecond=0).isoformat()


LATEST_OBSERVATIONS_CTE = """
WITH latest_observations AS (
    SELECT listing_id, MAX(observed_at) AS max_observed_at
    FROM listing_observations
    GROUP BY listing_id
),
latest_listing_observations AS (
    SELECT lo.*
    FROM listing_observations lo
    JOIN latest_observations latest
      ON latest.listing_id = lo.listing_id
     AND latest.max_observed_at = lo.observed_at
)
"""


class Repository:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def count_cards(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM cards").fetchone()
        return int(row["count"])

    def count_instruments(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM instruments").fetchone()
        return int(row["count"])

    def count_listings(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM source_listings").fetchone()
        return int(row["count"])

    def count_trades(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM trades").fetchone()
        return int(row["count"])

    def count_sentiment_points(self) -> int:
        row = self.connection.execute("SELECT COUNT(*) AS count FROM sentiment_points").fetchone()
        return int(row["count"])

    def get_card_id_by_slug(self, slug: str) -> int | None:
        row = self.connection.execute("SELECT id FROM cards WHERE slug = ?", (slug,)).fetchone()
        if row is None:
            return None
        return int(row["id"])

    def upsert_card(
        self,
        *,
        slug: str,
        name: str,
        set_name: str,
        card_number: str,
        language: str = "English",
        variant: str = "standard",
        image_url: str | None = None,
        tcg_api_id: str | None = None,
        tcgplayer_product_id: str | None = None,
    ) -> int:
        self.connection.execute(
            """
            INSERT INTO cards (
                slug, name, set_name, card_number, language, variant, image_url, tcg_api_id, tcgplayer_product_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(slug) DO UPDATE SET
                name = excluded.name,
                set_name = excluded.set_name,
                card_number = excluded.card_number,
                language = excluded.language,
                variant = excluded.variant,
                image_url = COALESCE(excluded.image_url, cards.image_url),
                tcg_api_id = COALESCE(excluded.tcg_api_id, cards.tcg_api_id),
                tcgplayer_product_id = COALESCE(excluded.tcgplayer_product_id, cards.tcgplayer_product_id)
            """,
            (
                slug,
                name,
                set_name,
                card_number,
                language,
                variant,
                image_url,
                tcg_api_id,
                tcgplayer_product_id,
            ),
        )
        card_id = self.get_card_id_by_slug(slug)
        if card_id is None:
            raise RuntimeError(f"Card insert failed for slug={slug}")
        return card_id

    def upsert_alias(self, *, card_id: int, alias: str, source: str | None = None) -> None:
        self.connection.execute(
            """
            INSERT INTO card_aliases (card_id, alias, source)
            VALUES (?, ?, ?)
            ON CONFLICT(card_id, alias) DO UPDATE SET source = COALESCE(excluded.source, card_aliases.source)
            """,
            (card_id, alias, source),
        )

    def upsert_instrument(self, *, card_id: int, grader: str, grade: int) -> int:
        self.connection.execute(
            """
            INSERT INTO instruments (card_id, grader, grade)
            VALUES (?, ?, ?)
            ON CONFLICT(card_id, grader, grade) DO NOTHING
            """,
            (card_id, grader, grade),
        )
        row = self.connection.execute(
            """
            SELECT id
            FROM instruments
            WHERE card_id = ? AND grader = ? AND grade = ?
            """,
            (card_id, grader, grade),
        ).fetchone()
        if row is None:
            raise RuntimeError("Instrument upsert failed")
        return int(row["id"])

    def upsert_listing(
        self,
        *,
        source: str,
        external_id: str,
        instrument_id: int | None,
        card_id: int | None,
        title: str,
        listing_type: str,
        url: str,
        seller: str | None,
        status: str,
        first_seen_at: str,
        last_seen_at: str,
    ) -> int:
        self.connection.execute(
            """
            INSERT INTO source_listings (
                source, external_id, instrument_id, card_id, title, listing_type, url, seller, status, first_seen_at, last_seen_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, external_id) DO UPDATE SET
                instrument_id = COALESCE(excluded.instrument_id, source_listings.instrument_id),
                card_id = COALESCE(excluded.card_id, source_listings.card_id),
                title = excluded.title,
                listing_type = excluded.listing_type,
                url = excluded.url,
                seller = COALESCE(excluded.seller, source_listings.seller),
                status = excluded.status,
                last_seen_at = excluded.last_seen_at
            """,
            (
                source,
                external_id,
                instrument_id,
                card_id,
                title,
                listing_type,
                url,
                seller,
                status,
                first_seen_at,
                last_seen_at,
            ),
        )
        row = self.connection.execute(
            "SELECT id FROM source_listings WHERE source = ? AND external_id = ?",
            (source, external_id),
        ).fetchone()
        if row is None:
            raise RuntimeError("Listing upsert failed")
        return int(row["id"])

    def add_listing_observation(
        self,
        *,
        listing_id: int,
        observed_at: str,
        price: float,
        bid_count: int | None = None,
        is_active: bool = True,
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO listing_observations (listing_id, observed_at, price, bid_count, is_active, raw_payload)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                listing_id,
                observed_at,
                price,
                bid_count,
                1 if is_active else 0,
                json.dumps(raw_payload) if raw_payload is not None else None,
            ),
        )

    def add_trade(
        self,
        *,
        source: str,
        external_id: str,
        instrument_id: int,
        card_id: int,
        title: str,
        url: str | None,
        price: float,
        sold_at: str,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO trades (source, external_id, instrument_id, card_id, title, url, price, sold_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, external_id) DO UPDATE SET
                price = excluded.price,
                sold_at = excluded.sold_at,
                title = excluded.title,
                url = COALESCE(excluded.url, trades.url)
            """,
            (source, external_id, instrument_id, card_id, title, url, price, sold_at),
        )

    def add_ebay_raw_listing(
        self,
        *,
        run_id: int,
        external_id: str,
        mode: str,
        listing_type: str,
        source_url: str,
        canonical_url: str | None,
        title: str,
        price: float,
        observed_at: str,
        bid_count: int | None = None,
        sold_at: str | None = None,
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO ebay_raw_listings (
                run_id, external_id, mode, listing_type, source_url, canonical_url, title, price,
                bid_count, sold_at, observed_at, raw_payload
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, external_id, mode) DO UPDATE SET
                listing_type = excluded.listing_type,
                source_url = excluded.source_url,
                canonical_url = excluded.canonical_url,
                title = excluded.title,
                price = excluded.price,
                bid_count = excluded.bid_count,
                sold_at = excluded.sold_at,
                observed_at = excluded.observed_at,
                raw_payload = excluded.raw_payload
            """,
            (
                run_id,
                external_id,
                mode,
                listing_type,
                source_url,
                canonical_url,
                title,
                price,
                bid_count,
                sold_at,
                observed_at,
                json.dumps(raw_payload) if raw_payload is not None else None,
            ),
        )

    def add_courtyard_raw_listing(
        self,
        *,
        run_id: int,
        external_id: str,
        query_text: str,
        source_url: str,
        title: str,
        price: float,
        observed_at: str,
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO courtyard_raw_listings (
                run_id, external_id, query_text, source_url, title, price, observed_at, raw_payload
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, external_id) DO UPDATE SET
                query_text = excluded.query_text,
                source_url = excluded.source_url,
                title = excluded.title,
                price = excluded.price,
                observed_at = excluded.observed_at,
                raw_payload = excluded.raw_payload
            """,
            (
                run_id,
                external_id,
                query_text,
                source_url,
                title,
                price,
                observed_at,
                json.dumps(raw_payload) if raw_payload is not None else None,
            ),
        )

    def add_reddit_raw_post(
        self,
        *,
        run_id: int,
        card_id: int,
        query_text: str,
        external_id: str,
        subreddit: str | None,
        title: str,
        url: str,
        author: str | None,
        score: int | None,
        num_comments: int | None,
        created_utc: str,
        fetched_at: str,
        raw_payload: dict[str, Any] | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO reddit_raw_posts (
                run_id, card_id, query_text, external_id, subreddit, title, url, author,
                score, num_comments, created_utc, fetched_at, raw_payload
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(run_id, external_id, card_id) DO UPDATE SET
                query_text = excluded.query_text,
                subreddit = excluded.subreddit,
                title = excluded.title,
                url = excluded.url,
                author = excluded.author,
                score = excluded.score,
                num_comments = excluded.num_comments,
                created_utc = excluded.created_utc,
                fetched_at = excluded.fetched_at,
                raw_payload = excluded.raw_payload
            """,
            (
                run_id,
                card_id,
                query_text,
                external_id,
                subreddit,
                title,
                url,
                author,
                score,
                num_comments,
                created_utc,
                fetched_at,
                json.dumps(raw_payload) if raw_payload is not None else None,
            ),
        )

    def add_sentiment(
        self,
        *,
        card_id: int,
        source: str,
        metric_name: str,
        metric_value: float,
        observed_at: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO sentiment_points (card_id, source, metric_name, metric_value, observed_at, context_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                card_id,
                source,
                metric_name,
                metric_value,
                observed_at,
                json.dumps(context) if context is not None else None,
            ),
        )

    def add_ambiguous_match(
        self,
        *,
        source: str,
        external_id: str | None,
        raw_title: str,
        raw_url: str | None,
        candidate_card_ids: Sequence[int],
        observed_grade: int | None,
        notes: str,
    ) -> None:
        existing_row = self.connection.execute(
            """
            SELECT id
            FROM ambiguous_matches
            WHERE source = ?
              AND COALESCE(external_id, '') = COALESCE(?, '')
              AND raw_title = ?
              AND status = 'open'
            LIMIT 1
            """,
            (source, external_id, raw_title),
        ).fetchone()
        if existing_row is not None:
            return
        self.connection.execute(
            """
            INSERT INTO ambiguous_matches (
                source, external_id, raw_title, raw_url, suggested_cards_json, observed_grade, notes
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                source,
                external_id,
                raw_title,
                raw_url,
                json.dumps(list(candidate_card_ids)),
                observed_grade,
                notes,
            ),
        )

    def create_ingest_run(self, *, source: str, run_type: str, status: str = "running") -> int:
        started_at = utc_now()
        cursor = self.connection.execute(
            """
            INSERT INTO ingest_runs (source, run_type, status, started_at)
            VALUES (?, ?, ?, ?)
            """,
            (source, run_type, status, started_at),
        )
        return int(cursor.lastrowid)

    def finish_ingest_run(
        self,
        *,
        run_id: int,
        status: str,
        items_seen: int,
        items_written: int,
        error_text: str | None = None,
    ) -> None:
        self.connection.execute(
            """
            UPDATE ingest_runs
            SET status = ?, finished_at = ?, items_seen = ?, items_written = ?, error_text = ?
            WHERE id = ?
            """,
            (status, utc_now(), items_seen, items_written, error_text, run_id),
        )

    def search_instruments(self, query: str = "", limit: int = 25) -> list[dict[str, Any]]:
        like_query = query.strip().lower()
        rows = self.connection.execute(
            """
            SELECT
                i.id,
                c.id AS card_id,
                c.slug,
                c.name,
                c.set_name,
                c.card_number,
                c.variant,
                i.grader,
                i.grade,
                COUNT(DISTINCT sl.id) AS listing_count,
                COUNT(DISTINCT t.id) AS trade_count
            FROM instruments i
            JOIN cards c ON c.id = i.card_id
            LEFT JOIN source_listings sl ON sl.instrument_id = i.id
            LEFT JOIN trades t ON t.instrument_id = i.id
            WHERE ? = ''
               OR lower(c.name || ' ' || c.set_name || ' ' || c.card_number || ' ' || c.variant || ' ' || i.grader || ' ' || i.grade) LIKE '%' || ? || '%'
            GROUP BY i.id, c.id
            HAVING COUNT(DISTINCT sl.id) > 0 OR COUNT(DISTINCT t.id) > 0
            ORDER BY listing_count DESC, trade_count DESC, i.grade DESC, c.name ASC
            LIMIT ?
            """,
            (like_query, like_query, limit),
        ).fetchall()
        return [self._instrument_row_to_dict(row) for row in rows]

    def list_instruments(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT
                i.id,
                c.id AS card_id,
                c.slug,
                c.name,
                c.set_name,
                c.card_number,
                c.variant,
                c.image_url,
                i.grader,
                i.grade
            FROM instruments i
            JOIN cards c ON c.id = i.card_id
            ORDER BY c.name ASC, i.grade DESC
            """
        ).fetchall()
        return [self._instrument_row_to_dict(row) for row in rows]

    def get_instrument(self, instrument_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            """
            SELECT
                i.id,
                c.id AS card_id,
                c.slug,
                c.name,
                c.set_name,
                c.card_number,
                c.variant,
                c.image_url,
                i.grader,
                i.grade
            FROM instruments i
            JOIN cards c ON c.id = i.card_id
            WHERE i.id = ?
            """,
            (instrument_id,),
        ).fetchone()
        if row is None:
            return None
        return self._instrument_row_to_dict(row)

    def get_market_summary(self, instrument_id: int) -> dict[str, Any] | None:
        instrument = self.get_instrument(instrument_id)
        if instrument is None:
            return None
        row = self.connection.execute(
            f"""
            {LATEST_OBSERVATIONS_CTE}
            SELECT
                MIN(CASE WHEN sl.listing_type = 'ask' AND llo.is_active = 1 THEN llo.price END) AS best_ask,
                MAX(
                    CASE
                        WHEN sl.listing_type = 'auction'
                         AND llo.is_active = 1
                         AND COALESCE(llo.bid_count, 0) > 0
                        THEN llo.price
                    END
                ) AS best_bid,
                SUM(CASE WHEN sl.listing_type = 'ask' AND llo.is_active = 1 THEN 1 ELSE 0 END) AS ask_count,
                SUM(
                    CASE
                        WHEN sl.listing_type = 'auction'
                         AND llo.is_active = 1
                         AND COALESCE(llo.bid_count, 0) > 0
                        THEN 1
                        ELSE 0
                    END
                ) AS bid_count,
                MAX(llo.observed_at) AS last_updated_at
            FROM source_listings sl
            JOIN latest_listing_observations llo ON llo.listing_id = sl.id
            WHERE sl.instrument_id = ?
            """,
            (instrument_id,),
        ).fetchone()
        last_trade = self.connection.execute(
            """
            SELECT price, sold_at, source
            FROM trades
            WHERE instrument_id = ?
            ORDER BY sold_at DESC
            LIMIT 1
            """,
            (instrument_id,),
        ).fetchone()
        best_bid = self._as_float(row["best_bid"])
        best_ask = self._as_float(row["best_ask"])
        return {
            "instrument": instrument,
            "best_bid": best_bid,
            "best_ask": best_ask,
            "spread": round(best_ask - best_bid, 2) if best_bid is not None and best_ask is not None else None,
            "ask_count": int(row["ask_count"] or 0),
            "bid_count": int(row["bid_count"] or 0),
            "last_updated_at": row["last_updated_at"],
            "last_trade": {
                "price": self._as_float(last_trade["price"]),
                "sold_at": last_trade["sold_at"],
                "source": last_trade["source"],
            }
            if last_trade
            else None,
        }

    def get_order_book(self, instrument_id: int) -> dict[str, list[dict[str, Any]]] | None:
        if self.get_instrument(instrument_id) is None:
            return None
        bids = self.connection.execute(
            f"""
            {LATEST_OBSERVATIONS_CTE}
            SELECT llo.price, COUNT(*) AS listing_count
            FROM source_listings sl
            JOIN latest_listing_observations llo ON llo.listing_id = sl.id
            WHERE sl.instrument_id = ?
              AND sl.listing_type = 'auction'
              AND llo.is_active = 1
              AND COALESCE(llo.bid_count, 0) > 0
            GROUP BY llo.price
            ORDER BY llo.price DESC
            """,
            (instrument_id,),
        ).fetchall()
        asks = self.connection.execute(
            f"""
            {LATEST_OBSERVATIONS_CTE}
            SELECT llo.price, COUNT(*) AS listing_count
            FROM source_listings sl
            JOIN latest_listing_observations llo ON llo.listing_id = sl.id
            WHERE sl.instrument_id = ?
              AND sl.listing_type = 'ask'
              AND llo.is_active = 1
            GROUP BY llo.price
            ORDER BY llo.price ASC
            """,
            (instrument_id,),
        ).fetchall()
        return {
            "bids": [{"price": self._as_float(row["price"]), "count": int(row["listing_count"])} for row in bids],
            "asks": [{"price": self._as_float(row["price"]), "count": int(row["listing_count"])} for row in asks],
        }

    def get_active_listings(self, instrument_id: int, limit: int = 12) -> list[dict[str, Any]] | None:
        if self.get_instrument(instrument_id) is None:
            return None
        rows = self.connection.execute(
            f"""
            {LATEST_OBSERVATIONS_CTE}
            SELECT
                sl.source,
                sl.title,
                sl.listing_type,
                sl.url,
                llo.price,
                llo.bid_count,
                llo.observed_at
            FROM source_listings sl
            JOIN latest_listing_observations llo ON llo.listing_id = sl.id
            WHERE sl.instrument_id = ?
              AND sl.status = 'active'
              AND llo.is_active = 1
            ORDER BY
                CASE WHEN sl.listing_type = 'ask' THEN 0 ELSE 1 END ASC,
                CASE WHEN sl.listing_type = 'ask' THEN llo.price END ASC,
                CASE WHEN sl.listing_type = 'auction' THEN llo.price END DESC,
                llo.observed_at DESC
            LIMIT ?
            """,
            (instrument_id, limit),
        ).fetchall()
        return [
            {
                "source": row["source"],
                "title": row["title"],
                "listing_type": row["listing_type"],
                "price": self._as_float(row["price"]),
                "observed_at": row["observed_at"],
                "bid_count": int(row["bid_count"]) if row["bid_count"] is not None else None,
                "url": row["url"],
            }
            for row in rows
        ]

    def get_trade_history(self, instrument_id: int, limit: int = 40) -> list[dict[str, Any]] | None:
        if self.get_instrument(instrument_id) is None:
            return None
        rows = self.connection.execute(
            """
            SELECT source, title, price, sold_at, url
            FROM trades
            WHERE instrument_id = ?
            ORDER BY sold_at ASC
            LIMIT ?
            """,
            (instrument_id, limit),
        ).fetchall()
        return [
            {
                "source": row["source"],
                "title": row["title"],
                "price": self._as_float(row["price"]),
                "sold_at": row["sold_at"],
                "url": row["url"],
            }
            for row in rows
        ]

    def get_card_sentiment(self, card_id: int) -> dict[str, Any] | None:
        card_row = self.connection.execute(
            "SELECT id, slug, name, set_name, card_number, variant FROM cards WHERE id = ?",
            (card_id,),
        ).fetchone()
        if card_row is None:
            return None
        metric_rows = self.connection.execute(
            """
            SELECT sp.source, sp.metric_name, sp.metric_value, sp.observed_at, sp.context_json
            FROM sentiment_points sp
            JOIN (
                SELECT card_id, source, metric_name, MAX(observed_at) AS observed_at
                FROM sentiment_points
                WHERE card_id = ?
                GROUP BY card_id, source, metric_name
            ) latest
              ON latest.card_id = sp.card_id
             AND latest.source = sp.source
             AND latest.metric_name = sp.metric_name
             AND latest.observed_at = sp.observed_at
            WHERE sp.card_id = ?
            """,
            (card_id, card_id),
        ).fetchall()
        metrics: dict[str, Any] = {}
        observed_at = None
        for row in metric_rows:
            key = f"{row['source']}:{row['metric_name']}"
            metrics[key] = self._as_float(row["metric_value"])
            observed_at = row["observed_at"]
        latest_reddit_run = self.connection.execute(
            """
            SELECT id
            FROM ingest_runs
            WHERE source = 'reddit'
              AND status = 'success'
            ORDER BY finished_at DESC, id DESC
            LIMIT 1
            """
        ).fetchone()
        reddit_posts: list[dict[str, Any]] = []
        if latest_reddit_run is not None:
            reddit_rows = self.connection.execute(
                """
                SELECT title, subreddit, author, score, num_comments, created_utc, url
                FROM reddit_raw_posts
                WHERE run_id = ?
                  AND card_id = ?
                ORDER BY created_utc DESC, score DESC
                LIMIT 5
                """,
                (int(latest_reddit_run["id"]), card_id),
            ).fetchall()
            reddit_posts = [
                {
                    "title": row["title"],
                    "subreddit": row["subreddit"],
                    "author": row["author"],
                    "score": int(row["score"]) if row["score"] is not None else None,
                    "num_comments": int(row["num_comments"]) if row["num_comments"] is not None else None,
                    "created_utc": row["created_utc"],
                    "url": row["url"],
                }
                for row in reddit_rows
            ]
        return {
            "card": {
                "id": int(card_row["id"]),
                "slug": card_row["slug"],
                "name": card_row["name"],
                "set_name": card_row["set_name"],
                "card_number": card_row["card_number"],
                "variant": card_row["variant"],
            },
            "observed_at": observed_at,
            "reddit_mentions_7d": metrics.get("reddit:mentions_7d"),
            "reddit_score_7d": metrics.get("reddit:score_7d"),
            "google_trends_score": metrics.get("google_trends:interest"),
            "avg_listing_age_days": metrics.get("listing_staleness:avg_listing_age_days"),
            "stale_listing_ratio": metrics.get("listing_staleness:stale_listing_ratio"),
            "reddit_posts": reddit_posts,
        }

    def list_ambiguous_matches(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT *
            FROM ambiguous_matches
            WHERE status = 'open'
            ORDER BY created_at DESC, id DESC
            """,
        ).fetchall()
        return [self._ambiguous_row_to_dict(row) for row in rows]

    def resolve_ambiguous_match(self, *, match_id: int, card_id: int, grade: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM ambiguous_matches WHERE id = ? AND status = 'open'",
            (match_id,),
        ).fetchone()
        if row is None:
            return None
        instrument_id = self.upsert_instrument(card_id=card_id, grader="PSA", grade=grade)
        self.connection.execute(
            """
            UPDATE ambiguous_matches
            SET status = 'resolved',
                resolved_at = ?,
                resolved_card_id = ?,
                resolved_grade = ?
            WHERE id = ?
            """,
            (utc_now(), card_id, grade, match_id),
        )
        return {
            "match_id": match_id,
            "instrument_id": instrument_id,
            "card_id": card_id,
            "grade": grade,
            "status": "resolved",
        }

    def list_cards(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT id, slug, name, set_name, card_number, variant
            FROM cards
            ORDER BY name ASC, set_name ASC
            """
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "set_name": row["set_name"],
                "card_number": row["card_number"],
                "variant": row["variant"],
            }
            for row in rows
        ]

    def list_observed_cards(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT DISTINCT c.id, c.slug, c.name, c.set_name, c.card_number, c.variant
            FROM cards c
            JOIN instruments i ON i.card_id = c.id
            LEFT JOIN source_listings sl ON sl.instrument_id = i.id
            LEFT JOIN trades t ON t.instrument_id = i.id
            GROUP BY c.id, c.slug, c.name, c.set_name, c.card_number, c.variant
            HAVING COUNT(DISTINCT sl.id) > 0 OR COUNT(DISTINCT t.id) > 0
            ORDER BY c.name ASC, c.set_name ASC
            """
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "set_name": row["set_name"],
                "card_number": row["card_number"],
                "variant": row["variant"],
            }
            for row in rows
        ]

    def get_card(self, card_id: int) -> dict[str, Any] | None:
        row = self.connection.execute(
            """
            SELECT id, slug, name, set_name, card_number, variant, image_url
            FROM cards
            WHERE id = ?
            """,
            (card_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "id": int(row["id"]),
            "slug": row["slug"],
            "name": row["name"],
            "set_name": row["set_name"],
            "card_number": row["card_number"],
            "variant": row["variant"],
            "image_url": row["image_url"],
        }

    def get_related_cards(self, card_id: int) -> list[dict[str, Any]]:
        card = self.get_card(card_id)
        if card is None:
            return []
        rows = self.connection.execute(
            """
            SELECT id, slug, name, set_name, card_number, variant
            FROM cards
            WHERE name = ?
              AND set_name = ?
              AND card_number = ?
            ORDER BY CASE WHEN id = ? THEN 0 ELSE 1 END, variant ASC
            """,
            (card["name"], card["set_name"], card["card_number"], card_id),
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "set_name": row["set_name"],
                "card_number": row["card_number"],
                "variant": row["variant"],
                "label": f"{row['name']} | {row['set_name']} | {row['card_number']}"
                + ("" if row["variant"] == "standard" else f" ({row['variant']})"),
            }
            for row in rows
        ]

    def mark_missing_listings_inactive(
        self,
        *,
        source: str,
        instrument_id: int,
        listing_type: str,
        seen_external_ids: Sequence[str],
        observed_at: str,
    ) -> int:
        placeholders = ",".join("?" for _ in seen_external_ids)
        params: list[Any] = [source, instrument_id, listing_type]
        query = """
            SELECT sl.id, sl.external_id, llo.price
            FROM source_listings sl
            JOIN (
                SELECT lo.listing_id, lo.price, lo.is_active
                FROM listing_observations lo
                JOIN (
                    SELECT listing_id, MAX(observed_at) AS max_observed_at
                    FROM listing_observations
                    GROUP BY listing_id
                ) latest
                  ON latest.listing_id = lo.listing_id
                 AND latest.max_observed_at = lo.observed_at
            ) llo ON llo.listing_id = sl.id
            WHERE sl.source = ?
              AND sl.instrument_id = ?
              AND sl.listing_type = ?
              AND sl.status = 'active'
              AND llo.is_active = 1
        """
        if seen_external_ids:
            query += f" AND sl.external_id NOT IN ({placeholders})"
            params.extend(seen_external_ids)

        rows = self.connection.execute(query, tuple(params)).fetchall()
        for row in rows:
            self.connection.execute(
                """
                UPDATE source_listings
                SET status = 'inactive', last_seen_at = ?
                WHERE id = ?
                """,
                (observed_at, int(row["id"])),
            )
            self.add_listing_observation(
                listing_id=int(row["id"]),
                observed_at=observed_at,
                price=float(row["price"]),
                is_active=False,
                raw_payload={"source": source, "transition": "not_seen_in_latest_sync"},
            )
        return len(rows)

    def clear_source_data(self, source: str) -> dict[str, int]:
        raw_listing_count = self._count_raw_listings_for_source(source)
        listing_ids = [
            int(row["id"])
            for row in self.connection.execute(
                "SELECT id FROM source_listings WHERE source = ?",
                (source,),
            ).fetchall()
        ]
        listing_observation_count = 0
        if listing_ids:
            placeholders = ",".join("?" for _ in listing_ids)
            listing_observation_count = int(
                self.connection.execute(
                    f"SELECT COUNT(*) AS count FROM listing_observations WHERE listing_id IN ({placeholders})",
                    tuple(listing_ids),
                ).fetchone()["count"]
            )

        listing_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM source_listings WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )
        trade_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM trades WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )
        ambiguous_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM ambiguous_matches WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )
        run_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM ingest_runs WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )

        self.connection.execute("DELETE FROM trades WHERE source = ?", (source,))
        self.connection.execute("DELETE FROM ambiguous_matches WHERE source = ?", (source,))
        self.connection.execute("DELETE FROM ingest_runs WHERE source = ?", (source,))
        self.connection.execute("DELETE FROM source_listings WHERE source = ?", (source,))

        return {
            "raw_listing_count": raw_listing_count,
            "listing_count": listing_count,
            "listing_observation_count": listing_observation_count,
            "trade_count": trade_count,
            "ambiguous_count": ambiguous_count,
            "run_count": run_count,
        }

    def clear_sentiment_source_data(self, source: str) -> dict[str, int]:
        raw_post_count = self._count_raw_sentiment_rows_for_source(source)
        sentiment_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM sentiment_points WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )
        run_count = int(
            self.connection.execute(
                "SELECT COUNT(*) AS count FROM ingest_runs WHERE source = ?",
                (source,),
            ).fetchone()["count"]
        )
        if source == "reddit":
            self.connection.execute("DELETE FROM reddit_raw_posts")
        self.connection.execute("DELETE FROM sentiment_points WHERE source = ?", (source,))
        self.connection.execute("DELETE FROM ingest_runs WHERE source = ?", (source,))
        return {
            "raw_post_count": raw_post_count,
            "sentiment_count": sentiment_count,
            "run_count": run_count,
        }

    def _instrument_row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        variant = row["variant"]
        variant_suffix = "" if variant == "standard" else f" ({variant})"
        label = f"{row['name']}{variant_suffix} | {row['set_name']} | {row['card_number']} | {row['grader']} {row['grade']}"
        return {
            "id": int(row["id"]),
            "card_id": int(row["card_id"]),
            "slug": row["slug"],
            "name": row["name"],
            "set_name": row["set_name"],
            "card_number": row["card_number"],
            "variant": variant,
            "grader": row["grader"],
            "grade": int(row["grade"]),
            "label": label,
            "image_url": row["image_url"] if "image_url" in row.keys() else None,
        }

    def _ambiguous_row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        candidate_ids = json.loads(row["suggested_cards_json"] or "[]")
        candidate_rows = self._fetch_cards_by_ids(candidate_ids)
        return {
            "id": int(row["id"]),
            "source": row["source"],
            "external_id": row["external_id"],
            "raw_title": row["raw_title"],
            "raw_url": row["raw_url"],
            "observed_grade": row["observed_grade"],
            "notes": row["notes"],
            "created_at": row["created_at"],
            "candidates": candidate_rows,
        }

    def _fetch_cards_by_ids(self, card_ids: Sequence[int]) -> list[dict[str, Any]]:
        if not card_ids:
            return []
        placeholders = ",".join("?" for _ in card_ids)
        rows = self.connection.execute(
            f"""
            SELECT id, slug, name, set_name, card_number, variant
            FROM cards
            WHERE id IN ({placeholders})
            ORDER BY name ASC
            """,
            tuple(card_ids),
        ).fetchall()
        return [
            {
                "id": int(row["id"]),
                "slug": row["slug"],
                "name": row["name"],
                "set_name": row["set_name"],
                "card_number": row["card_number"],
                "variant": row["variant"],
                "label": f"{row['name']} | {row['set_name']} | {row['card_number']}",
            }
            for row in rows
        ]

    @staticmethod
    def _as_float(value: Any) -> float | None:
        if value is None:
            return None
        return round(float(value), 2)

    def _count_raw_listings_for_source(self, source: str) -> int:
        if source == "ebay":
            row = self.connection.execute("SELECT COUNT(*) AS count FROM ebay_raw_listings").fetchone()
            return int(row["count"])
        if source == "courtyard":
            row = self.connection.execute("SELECT COUNT(*) AS count FROM courtyard_raw_listings").fetchone()
            return int(row["count"])
        return 0

    def _count_raw_sentiment_rows_for_source(self, source: str) -> int:
        if source == "reddit":
            row = self.connection.execute("SELECT COUNT(*) AS count FROM reddit_raw_posts").fetchone()
            return int(row["count"])
        return 0


def iso_days_ago(days: int) -> str:
    return (datetime.now(tz=timezone.utc) - timedelta(days=days)).replace(microsecond=0).isoformat()
