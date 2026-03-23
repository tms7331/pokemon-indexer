from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path
import sys
from typing import Any

if __package__ in {None, ""}:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from app.db import connection_ctx, init_db
    from app.repository import Repository
else:
    from .db import connection_ctx, init_db
    from .repository import Repository


def build_ebay_report(repository: Repository) -> str:
    sections = [
        ("eBay Listings", _fetch_listings(repository)),
        ("eBay Trades", _fetch_trades(repository)),
        ("eBay Ambiguous Matches", _fetch_ambiguous(repository)),
        ("eBay Ingest Runs", _fetch_runs(repository)),
    ]
    parts = []
    for title, rows in sections:
        parts.append(render_table(title, rows))
    return "\n\n".join(parts)


def render_table(title: str, rows: list[dict[str, Any]]) -> str:
    if not rows:
        return f"{title}\n(no rows)"

    columns = list(rows[0].keys())
    widths = {
        column: max(
            len(column),
            *(len(_format_value(row.get(column))) for row in rows),
        )
        for column in columns
    }
    header = " | ".join(column.ljust(widths[column]) for column in columns)
    divider = "-+-".join("-" * widths[column] for column in columns)
    body = "\n".join(
        " | ".join(_format_value(row.get(column)).ljust(widths[column]) for column in columns)
        for row in rows
    )
    return f"{title}\n{header}\n{divider}\n{body}"


def _fetch_listings(repository: Repository) -> list[dict[str, Any]]:
    rows = repository.connection.execute(
        """
        WITH latest_observations AS (
            SELECT listing_id, MAX(observed_at) AS max_observed_at
            FROM listing_observations
            GROUP BY listing_id
        )
        SELECT
            sl.id,
            sl.external_id,
            sl.listing_type,
            sl.status,
            c.name || ' | ' || c.set_name || ' | ' || c.card_number || ' | ' || i.grader || ' ' || i.grade AS instrument,
            lo.price,
            lo.bid_count,
            sl.first_seen_at,
            sl.last_seen_at,
            sl.url,
            sl.title,
            lo.raw_payload
        FROM source_listings sl
        JOIN latest_observations latest ON latest.listing_id = sl.id
        JOIN listing_observations lo ON lo.listing_id = latest.listing_id AND lo.observed_at = latest.max_observed_at
        LEFT JOIN instruments i ON i.id = sl.instrument_id
        LEFT JOIN cards c ON c.id = sl.card_id
        WHERE sl.source = 'ebay'
        ORDER BY sl.last_seen_at DESC, sl.id DESC
        """
    ).fetchall()
    result = []
    for row in rows:
        payload = json.loads(row["raw_payload"]) if row["raw_payload"] else {}
        result.append(
            {
                "id": row["id"],
                "external_id": row["external_id"],
                "type": row["listing_type"],
                "status": row["status"],
                "instrument": _truncate(row["instrument"], 48),
                "price": row["price"],
                "bids": row["bid_count"] if row["bid_count"] is not None else "",
                "first_seen": row["first_seen_at"],
                "last_seen": row["last_seen_at"],
                "url": _truncate(row["url"], 48),
                "title": _truncate(row["title"], 70),
                "source_url": _truncate(payload.get("source_url", ""), 48),
            }
        )
    return result


def _fetch_trades(repository: Repository) -> list[dict[str, Any]]:
    rows = repository.connection.execute(
        """
        SELECT
            t.id,
            t.external_id,
            c.name || ' | ' || c.set_name || ' | ' || c.card_number || ' | ' || i.grader || ' ' || i.grade AS instrument,
            t.price,
            t.sold_at,
            t.url,
            t.title
        FROM trades t
        JOIN instruments i ON i.id = t.instrument_id
        JOIN cards c ON c.id = t.card_id
        WHERE t.source = 'ebay'
        ORDER BY t.sold_at DESC, t.id DESC
        """
    ).fetchall()
    return [
        {
            "id": row["id"],
            "external_id": row["external_id"],
            "instrument": _truncate(row["instrument"], 48),
            "price": row["price"],
            "sold_at": row["sold_at"],
            "url": _truncate(row["url"], 48),
            "title": _truncate(row["title"], 70),
        }
        for row in rows
    ]


def _fetch_ambiguous(repository: Repository) -> list[dict[str, Any]]:
    rows = repository.connection.execute(
        """
        SELECT id, external_id, observed_grade, status, created_at, raw_url, raw_title, notes
        FROM ambiguous_matches
        WHERE source = 'ebay'
        ORDER BY created_at DESC, id DESC
        """
    ).fetchall()
    return [
        {
            "id": row["id"],
            "external_id": row["external_id"],
            "grade": row["observed_grade"],
            "status": row["status"],
            "created_at": row["created_at"],
            "raw_url": _truncate(row["raw_url"], 48),
            "raw_title": _truncate(row["raw_title"], 70),
            "notes": _truncate(row["notes"], 70),
        }
        for row in rows
    ]


def _fetch_runs(repository: Repository) -> list[dict[str, Any]]:
    rows = repository.connection.execute(
        """
        SELECT id, run_type, status, started_at, finished_at, items_seen, items_written, error_text
        FROM ingest_runs
        WHERE source = 'ebay'
        ORDER BY id DESC
        """
    ).fetchall()
    return [
        {
            "id": row["id"],
            "run_type": row["run_type"],
            "status": row["status"],
            "started_at": row["started_at"],
            "finished_at": row["finished_at"],
            "seen": row["items_seen"],
            "written": row["items_written"],
            "error": _truncate(row["error_text"], 70),
        }
        for row in rows
    ]


def _truncate(value: Any, max_width: int) -> str:
    text = _format_value(value)
    if len(text) <= max_width:
        return text
    return text[: max_width - 1] + "…"


def _format_value(value: Any) -> str:
    if value is None:
        return ""
    return str(value)


def main() -> None:
    init_db()
    with connection_ctx() as connection:
        print(build_ebay_report(Repository(connection)))


if __name__ == "__main__":
    main()
