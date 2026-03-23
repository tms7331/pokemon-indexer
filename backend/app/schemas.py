from __future__ import annotations

from pydantic import BaseModel, Field


class InstrumentSummary(BaseModel):
    id: int
    card_id: int
    slug: str
    name: str
    set_name: str
    card_number: str
    variant: str
    grader: str
    grade: int
    label: str
    image_url: str | None = None


class TradePoint(BaseModel):
    source: str
    title: str
    price: float
    sold_at: str
    url: str | None = None


class ActiveListing(BaseModel):
    source: str
    title: str
    listing_type: str
    price: float
    observed_at: str
    bid_count: int | None = None
    url: str | None = None


class MarketTradeSummary(BaseModel):
    price: float
    sold_at: str
    source: str


class MarketSummary(BaseModel):
    instrument: InstrumentSummary
    best_bid: float | None = None
    best_ask: float | None = None
    spread: float | None = None
    ask_count: int
    bid_count: int
    last_updated_at: str | None = None
    last_trade: MarketTradeSummary | None = None


class OrderBookLevel(BaseModel):
    price: float
    count: int


class OrderBook(BaseModel):
    bids: list[OrderBookLevel] = Field(default_factory=list)
    asks: list[OrderBookLevel] = Field(default_factory=list)


class SentimentCard(BaseModel):
    id: int
    slug: str
    name: str
    set_name: str
    card_number: str
    variant: str


class RedditPost(BaseModel):
    title: str
    subreddit: str | None = None
    author: str | None = None
    score: int | None = None
    num_comments: int | None = None
    created_utc: str
    url: str


class SentimentSnapshot(BaseModel):
    card: SentimentCard
    observed_at: str | None = None
    reddit_mentions_7d: float | None = None
    reddit_score_7d: float | None = None
    google_trends_score: float | None = None
    avg_listing_age_days: float | None = None
    stale_listing_ratio: float | None = None
    reddit_posts: list[RedditPost] = Field(default_factory=list)


class ReviewCandidate(BaseModel):
    id: int
    slug: str
    name: str
    set_name: str
    card_number: str
    variant: str
    label: str


class ReviewItem(BaseModel):
    id: int
    source: str
    external_id: str | None = None
    raw_title: str
    raw_url: str | None = None
    observed_grade: int | None = None
    notes: str | None = None
    created_at: str
    candidates: list[ReviewCandidate]


class ReviewResolutionRequest(BaseModel):
    card_id: int
    grade: int


class ReviewResolutionResponse(BaseModel):
    match_id: int
    instrument_id: int
    card_id: int
    grade: int
    status: str
