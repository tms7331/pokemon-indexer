from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from ..repository import Repository, utc_now


SEARCH_API_URL = "https://www.reddit.com/search.json"
USER_AGENT = "pokemon-index-poc/0.1"
STALE_LISTING_DAYS = 7


@dataclass(frozen=True)
class RedditPost:
    external_id: str
    title: str
    url: str
    subreddit: str | None
    author: str | None
    score: int | None
    num_comments: int | None
    created_utc: str
    raw_payload: dict[str, object]


@dataclass(frozen=True)
class SentimentSyncResult:
    cards_seen: int
    posts_written: int
    metrics_written: int


def sync_sentiment(repository: Repository, *, limit_per_query: int = 10) -> SentimentSyncResult:
    reddit_result = sync_reddit_sentiment(repository, limit_per_query=limit_per_query)
    listing_result = sync_listing_staleness(repository)
    return SentimentSyncResult(
        cards_seen=max(reddit_result.cards_seen, listing_result.cards_seen),
        posts_written=reddit_result.posts_written,
        metrics_written=reddit_result.metrics_written + listing_result.metrics_written,
    )


def sync_reddit_sentiment(repository: Repository, *, limit_per_query: int = 10) -> SentimentSyncResult:
    run_id = repository.create_ingest_run(source="reddit", run_type="sentiment_sync")
    cards_seen = 0
    posts_written = 0
    metrics_written = 0
    observed_at = utc_now()
    try:
        for card in repository.list_observed_cards():
            cards_seen += 1
            posts = fetch_card_posts(card, limit_per_query=limit_per_query)
            seven_days_ago = datetime.now(tz=timezone.utc) - timedelta(days=7)
            mentions_7d = 0
            score_7d = 0
            for post in posts:
                repository.add_reddit_raw_post(
                    run_id=run_id,
                    card_id=card["id"],
                    query_text=str(post.raw_payload.get("query", "")),
                    external_id=post.external_id,
                    subreddit=post.subreddit,
                    title=post.title,
                    url=post.url,
                    author=post.author,
                    score=post.score,
                    num_comments=post.num_comments,
                    created_utc=post.created_utc,
                    fetched_at=observed_at,
                    raw_payload=post.raw_payload,
                )
                posts_written += 1
                created_at = datetime.fromisoformat(post.created_utc)
                if created_at >= seven_days_ago:
                    mentions_7d += 1
                    score_7d += max(post.score or 0, 0) + max(post.num_comments or 0, 0)

            repository.add_sentiment(
                card_id=card["id"],
                source="reddit",
                metric_name="mentions_7d",
                metric_value=float(mentions_7d),
                observed_at=observed_at,
                context={"window_days": 7},
            )
            repository.add_sentiment(
                card_id=card["id"],
                source="reddit",
                metric_name="score_7d",
                metric_value=float(score_7d),
                observed_at=observed_at,
                context={"window_days": 7},
            )
            metrics_written += 2

        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=cards_seen,
            items_written=posts_written + metrics_written,
        )
        return SentimentSyncResult(cards_seen=cards_seen, posts_written=posts_written, metrics_written=metrics_written)
    except Exception as exc:
        repository.finish_ingest_run(
            run_id=run_id,
            status="failed",
            items_seen=cards_seen,
            items_written=posts_written + metrics_written,
            error_text=str(exc),
        )
        raise


def sync_listing_staleness(repository: Repository) -> SentimentSyncResult:
    run_id = repository.create_ingest_run(source="listing_staleness", run_type="sentiment_sync")
    cards_seen = 0
    metrics_written = 0
    observed_at = utc_now()
    try:
        now = datetime.now(tz=timezone.utc)
        for card in repository.list_observed_cards():
            cards_seen += 1
            rows = repository.connection.execute(
                """
                WITH latest_observations AS (
                    SELECT listing_id, MAX(observed_at) AS max_observed_at
                    FROM listing_observations
                    GROUP BY listing_id
                )
                SELECT sl.first_seen_at
                FROM source_listings sl
                JOIN latest_observations latest ON latest.listing_id = sl.id
                JOIN listing_observations lo ON lo.listing_id = latest.listing_id AND lo.observed_at = latest.max_observed_at
                WHERE sl.card_id = ?
                  AND sl.listing_type = 'ask'
                  AND sl.status = 'active'
                  AND lo.is_active = 1
                """,
                (card["id"],),
            ).fetchall()
            if rows:
                ages = [
                    max((now - datetime.fromisoformat(row["first_seen_at"])).total_seconds() / 86400.0, 0.0)
                    for row in rows
                ]
                avg_age = round(sum(ages) / len(ages), 2)
                stale_ratio = round(sum(1 for age in ages if age >= STALE_LISTING_DAYS) / len(ages), 2)
            else:
                avg_age = 0.0
                stale_ratio = 0.0

            repository.add_sentiment(
                card_id=card["id"],
                source="listing_staleness",
                metric_name="avg_listing_age_days",
                metric_value=avg_age,
                observed_at=observed_at,
                context={"stale_days_threshold": STALE_LISTING_DAYS},
            )
            repository.add_sentiment(
                card_id=card["id"],
                source="listing_staleness",
                metric_name="stale_listing_ratio",
                metric_value=stale_ratio,
                observed_at=observed_at,
                context={"stale_days_threshold": STALE_LISTING_DAYS},
            )
            metrics_written += 2

        repository.finish_ingest_run(
            run_id=run_id,
            status="success",
            items_seen=cards_seen,
            items_written=metrics_written,
        )
        return SentimentSyncResult(cards_seen=cards_seen, posts_written=0, metrics_written=metrics_written)
    except Exception as exc:
        repository.finish_ingest_run(
            run_id=run_id,
            status="failed",
            items_seen=cards_seen,
            items_written=metrics_written,
            error_text=str(exc),
        )
        raise


def fetch_card_posts(card: dict[str, object], *, limit_per_query: int) -> list[RedditPost]:
    posts_by_id: dict[str, RedditPost] = {}
    for query in build_search_queries(card):
        for post in fetch_search_results(query, limit=limit_per_query):
            posts_by_id.setdefault(post.external_id, post)
    return list(posts_by_id.values())


def build_search_queries(card: dict[str, object]) -> list[str]:
    name = str(card["name"])
    set_name = str(card["set_name"])
    queries = [
        f'"{name}" pokemon',
        f'"{name}" "{set_name}" pokemon',
    ]
    if str(card["variant"]) != "standard":
        queries.insert(1, f'"{name}" "{card["variant"]}" pokemon')
    deduped: list[str] = []
    seen: set[str] = set()
    for query in queries:
        if query not in seen:
            deduped.append(query)
            seen.add(query)
    return deduped


def fetch_search_results(query: str, *, limit: int) -> list[RedditPost]:
    params = urlencode(
        {
            "q": query,
            "limit": str(limit),
            "sort": "new",
            "t": "week",
            "type": "link",
            "restrict_sr": "0",
        }
    )
    request = Request(
        f"{SEARCH_API_URL}?{params}",
        headers={"User-Agent": USER_AGENT},
    )
    with urlopen(request, timeout=20) as response:
        payload = json.loads(response.read().decode("utf-8"))

    posts: list[RedditPost] = []
    for child in payload.get("data", {}).get("children", []):
        data = child.get("data", {})
        external_id = data.get("id")
        permalink = data.get("permalink")
        title = data.get("title")
        if not external_id or not permalink or not title:
            continue
        created_ts = float(data.get("created_utc", 0))
        created_utc = datetime.fromtimestamp(created_ts, tz=timezone.utc).replace(microsecond=0).isoformat()
        raw_payload = dict(data)
        raw_payload["query"] = query
        posts.append(
            RedditPost(
                external_id=str(external_id),
                title=str(title),
                url=f"https://www.reddit.com{permalink}",
                subreddit=data.get("subreddit"),
                author=data.get("author"),
                score=int(data["score"]) if data.get("score") is not None else None,
                num_comments=int(data["num_comments"]) if data.get("num_comments") is not None else None,
                created_utc=created_utc,
                raw_payload=raw_payload,
            )
        )
    return posts


def sentiment_ingest_note() -> str:
    return (
        "Live sentiment sync is Reddit-first for the POC. Run `pokemon-index sync-sentiment` "
        "to fetch recent Reddit posts for observed cards and derive listing staleness metrics."
    )
