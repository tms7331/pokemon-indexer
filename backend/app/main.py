from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from .config import LOCAL_DEV_ORIGIN_REGEX, SEED_DEMO_DATA, get_allowed_origins
from .connectors.base import SOURCE_CAPABILITIES
from .db import connection_ctx, init_db
from .repository import Repository
from .schemas import (
    ActiveListing,
    MarketSummary,
    OrderBook,
    ReviewItem,
    ReviewResolutionRequest,
    ReviewResolutionResponse,
    SentimentSnapshot,
    TradePoint,
)
from .seed import seed_demo_market_data, seed_reference_data


def get_repository() -> Repository:
    with connection_ctx() as connection:
        yield Repository(connection)


app = FastAPI(
    title="Pokemon Price Index API",
    version="0.1.0",
    description="Proof-of-concept API for graded Pokemon card market and sentiment data.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_origin_regex=LOCAL_DEV_ORIGIN_REGEX,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    init_db()
    with connection_ctx() as connection:
        repository = Repository(connection)
        seed_reference_data(repository)
        if SEED_DEMO_DATA:
            seed_demo_market_data(repository)


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/capabilities")
def list_capabilities() -> list[dict[str, str | bool]]:
    return [capability.__dict__ for capability in SOURCE_CAPABILITIES]


@app.get("/api/instruments/search")
def search_instruments(q: str = "", limit: int = 25, repository: Repository = Depends(get_repository)) -> list[dict]:
    return repository.search_instruments(query=q, limit=limit)


@app.get("/api/instruments/{instrument_id}/summary", response_model=MarketSummary)
def get_summary(instrument_id: int, repository: Repository = Depends(get_repository)) -> MarketSummary:
    summary = repository.get_market_summary(instrument_id)
    if summary is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return MarketSummary.model_validate(summary)


@app.get("/api/instruments/{instrument_id}/order-book", response_model=OrderBook)
def get_order_book(instrument_id: int, repository: Repository = Depends(get_repository)) -> OrderBook:
    order_book = repository.get_order_book(instrument_id)
    if order_book is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return OrderBook.model_validate(order_book)


@app.get("/api/instruments/{instrument_id}/listings", response_model=list[ActiveListing])
def get_active_listings(instrument_id: int, repository: Repository = Depends(get_repository)) -> list[ActiveListing]:
    listings = repository.get_active_listings(instrument_id)
    if listings is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return [ActiveListing.model_validate(listing) for listing in listings]


@app.get("/api/instruments/{instrument_id}/trades", response_model=list[TradePoint])
def get_trades(instrument_id: int, repository: Repository = Depends(get_repository)) -> list[TradePoint]:
    trades = repository.get_trade_history(instrument_id)
    if trades is None:
        raise HTTPException(status_code=404, detail="Instrument not found")
    return [TradePoint.model_validate(trade) for trade in trades]


@app.get("/api/cards/{card_id}/sentiment", response_model=SentimentSnapshot)
def get_sentiment(card_id: int, repository: Repository = Depends(get_repository)) -> SentimentSnapshot:
    sentiment = repository.get_card_sentiment(card_id)
    if sentiment is None:
        raise HTTPException(status_code=404, detail="Card not found")
    return SentimentSnapshot.model_validate(sentiment)


@app.get("/api/review/ambiguous-listings", response_model=list[ReviewItem])
def list_review_items(repository: Repository = Depends(get_repository)) -> list[ReviewItem]:
    return [ReviewItem.model_validate(item) for item in repository.list_ambiguous_matches()]


@app.post("/api/review/ambiguous-listings/{match_id}/resolve", response_model=ReviewResolutionResponse)
def resolve_review_item(
    match_id: int,
    payload: ReviewResolutionRequest,
    repository: Repository = Depends(get_repository),
) -> ReviewResolutionResponse:
    result = repository.resolve_ambiguous_match(match_id=match_id, card_id=payload.card_id, grade=payload.grade)
    if result is None:
        raise HTTPException(status_code=404, detail="Review item not found")
    return ReviewResolutionResponse.model_validate(result)
