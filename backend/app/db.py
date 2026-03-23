from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Iterator

from .config import DATABASE_PATH, ensure_data_dir


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS cards (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        slug TEXT NOT NULL UNIQUE,
        name TEXT NOT NULL,
        set_name TEXT NOT NULL,
        card_number TEXT NOT NULL,
        language TEXT NOT NULL DEFAULT 'English',
        variant TEXT NOT NULL DEFAULT 'standard',
        image_url TEXT,
        tcg_api_id TEXT,
        tcgplayer_product_id TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS card_aliases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
        alias TEXT NOT NULL,
        source TEXT,
        UNIQUE(card_id, alias)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS instruments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
        grader TEXT NOT NULL,
        grade INTEGER NOT NULL,
        observed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(card_id, grader, grade)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS source_listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        external_id TEXT NOT NULL,
        instrument_id INTEGER REFERENCES instruments(id) ON DELETE SET NULL,
        card_id INTEGER REFERENCES cards(id) ON DELETE SET NULL,
        title TEXT NOT NULL,
        listing_type TEXT NOT NULL,
        url TEXT NOT NULL,
        currency TEXT NOT NULL DEFAULT 'USD',
        seller TEXT,
        status TEXT NOT NULL DEFAULT 'active',
        first_seen_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL,
        UNIQUE(source, external_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS listing_observations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        listing_id INTEGER NOT NULL REFERENCES source_listings(id) ON DELETE CASCADE,
        observed_at TEXT NOT NULL,
        price REAL NOT NULL,
        bid_count INTEGER,
        is_active INTEGER NOT NULL DEFAULT 1,
        raw_payload TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS trades (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        external_id TEXT NOT NULL,
        instrument_id INTEGER NOT NULL REFERENCES instruments(id) ON DELETE CASCADE,
        card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        url TEXT,
        price REAL NOT NULL,
        currency TEXT NOT NULL DEFAULT 'USD',
        sold_at TEXT NOT NULL,
        UNIQUE(source, external_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS sentiment_points (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
        source TEXT NOT NULL,
        metric_name TEXT NOT NULL,
        metric_value REAL NOT NULL,
        observed_at TEXT NOT NULL,
        context_json TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ambiguous_matches (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        external_id TEXT,
        raw_title TEXT NOT NULL,
        raw_url TEXT,
        suggested_cards_json TEXT,
        observed_grade INTEGER,
        notes TEXT,
        status TEXT NOT NULL DEFAULT 'open',
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        resolved_at TEXT,
        resolved_card_id INTEGER REFERENCES cards(id) ON DELETE SET NULL,
        resolved_grade INTEGER
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ingest_runs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source TEXT NOT NULL,
        run_type TEXT NOT NULL,
        status TEXT NOT NULL,
        started_at TEXT NOT NULL,
        finished_at TEXT,
        items_seen INTEGER NOT NULL DEFAULT 0,
        items_written INTEGER NOT NULL DEFAULT 0,
        error_text TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS ebay_raw_listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL REFERENCES ingest_runs(id) ON DELETE CASCADE,
        external_id TEXT NOT NULL,
        mode TEXT NOT NULL,
        listing_type TEXT NOT NULL,
        source_url TEXT NOT NULL,
        canonical_url TEXT,
        title TEXT NOT NULL,
        price REAL NOT NULL,
        bid_count INTEGER,
        sold_at TEXT,
        observed_at TEXT NOT NULL,
        raw_payload TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(run_id, external_id, mode)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS courtyard_raw_listings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL REFERENCES ingest_runs(id) ON DELETE CASCADE,
        external_id TEXT NOT NULL,
        query_text TEXT NOT NULL,
        source_url TEXT NOT NULL,
        title TEXT NOT NULL,
        price REAL NOT NULL,
        observed_at TEXT NOT NULL,
        raw_payload TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(run_id, external_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS reddit_raw_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL REFERENCES ingest_runs(id) ON DELETE CASCADE,
        card_id INTEGER NOT NULL REFERENCES cards(id) ON DELETE CASCADE,
        query_text TEXT NOT NULL,
        external_id TEXT NOT NULL,
        subreddit TEXT,
        title TEXT NOT NULL,
        url TEXT NOT NULL,
        author TEXT,
        score INTEGER,
        num_comments INTEGER,
        created_utc TEXT NOT NULL,
        fetched_at TEXT NOT NULL,
        raw_payload TEXT,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(run_id, external_id, card_id)
    )
    """,
]


def get_connection() -> sqlite3.Connection:
    ensure_data_dir()
    # FastAPI may create the dependency and run the sync endpoint in different threads.
    # This local/internal app uses one short-lived connection per request, so disabling
    # SQLite's same-thread guard is the pragmatic fix.
    connection = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def connection_ctx() -> Iterator[sqlite3.Connection]:
    connection = get_connection()
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    with connection_ctx() as connection:
        for statement in SCHEMA_STATEMENTS:
            connection.execute(statement)
