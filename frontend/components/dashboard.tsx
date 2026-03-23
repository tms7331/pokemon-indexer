"use client";

import { useEffect, useState } from "react";

import {
  formatCurrency,
  formatRelativeDate,
  getListings,
  getMarketSummary,
  getOrderBook,
  getSentiment,
  getTrades,
  searchInstruments,
  type ActiveListing,
  type InstrumentSummary,
  type MarketSummary,
  type OrderBook,
  type SentimentSnapshot,
  type TradePoint
} from "../lib/api";


function buildTradePath(trades: TradePoint[]) {
  if (trades.length < 2) {
    return "";
  }
  const prices = trades.map((trade) => trade.price);
  const min = Math.min(...prices);
  const max = Math.max(...prices);
  const height = 180;
  const width = 560;
  const padding = 20;
  return trades
    .map((trade, index) => {
      const x =
        padding +
        (index / Math.max(1, trades.length - 1)) * (width - padding * 2);
      const normalized = max === min ? 0.5 : (trade.price - min) / (max - min);
      const y = height - padding - normalized * (height - padding * 2);
      return `${x},${y}`;
    })
    .join(" ");
}


function TradeHistoryChart({ trades }: { trades: TradePoint[] }) {
  if (!trades.length) {
    return <div className="empty-panel">No historical trades yet.</div>;
  }
  const path = buildTradePath(trades);
  const latest = trades[trades.length - 1];
  return (
    <div className="chart-card">
      <div className="chart-header">
        <div>
          <p className="eyebrow">Historical Trades</p>
          <h3>{formatCurrency(latest.price)} latest sale</h3>
        </div>
        <p className="muted">{formatRelativeDate(latest.sold_at)}</p>
      </div>
      <svg viewBox="0 0 560 180" className="chart-svg" role="img" aria-label="Historical trade chart">
        <defs>
          <linearGradient id="trade-line" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#ff7a18" />
            <stop offset="100%" stopColor="#ffbf69" />
          </linearGradient>
        </defs>
        <polyline
          fill="none"
          stroke="url(#trade-line)"
          strokeWidth="4"
          strokeLinejoin="round"
          strokeLinecap="round"
          points={path}
        />
      </svg>
      <div className="trade-list">
        {trades.slice().reverse().map((trade) => (
          <div className="trade-row" key={`${trade.source}-${trade.sold_at}-${trade.price}`}>
            <span>{formatRelativeDate(trade.sold_at)}</span>
            <span>{trade.source}</span>
            <strong>{formatCurrency(trade.price)}</strong>
          </div>
        ))}
      </div>
    </div>
  );
}


function OrderBookTable({ orderBook }: { orderBook: OrderBook | null }) {
  if (!orderBook) {
    return <div className="empty-panel">Select an instrument to load the order book.</div>;
  }

  return (
    <div className="book-grid">
      <div className="book-side">
        <div className="book-header">
          <h3>Bids</h3>
          <p className="muted">Active auction bids with at least one bidder</p>
        </div>
        {orderBook.bids.length ? (
          orderBook.bids.map((level) => (
            <div className="book-level bid" key={`bid-${level.price}`}>
              <span>{formatCurrency(level.price)}</span>
              <span>{level.count} listings</span>
            </div>
          ))
        ) : (
          <div className="empty-panel compact">No bid-side liquidity observed.</div>
        )}
      </div>
      <div className="book-side">
        <div className="book-header">
          <h3>Asks</h3>
          <p className="muted">Fixed-price inventory grouped by listing price</p>
        </div>
        {orderBook.asks.length ? (
          orderBook.asks.map((level) => (
            <div className="book-level ask" key={`ask-${level.price}`}>
              <span>{formatCurrency(level.price)}</span>
              <span>{level.count} listings</span>
            </div>
          ))
        ) : (
          <div className="empty-panel compact">No active asks observed.</div>
        )}
      </div>
    </div>
  );
}


function SentimentPanel({ sentiment }: { sentiment: SentimentSnapshot | null }) {
  if (!sentiment) {
    return <div className="empty-panel">No sentiment data loaded.</div>;
  }
  const staleRatio = sentiment.stale_listing_ratio
    ? `${Math.round(sentiment.stale_listing_ratio * 100)}%`
    : "N/A";

  return (
    <div className="sentiment-grid">
      <div className="metric-card">
        <p className="eyebrow">Reddit</p>
        <h3>{sentiment.reddit_mentions_7d ?? "N/A"}</h3>
        <p className="muted">Mentions over 7 days</p>
      </div>
      <div className="metric-card">
        <p className="eyebrow">Reddit Score</p>
        <h3>{sentiment.reddit_score_7d ?? "N/A"}</h3>
        <p className="muted">Aggregate engagement score</p>
      </div>
      <div className="metric-card">
        <p className="eyebrow">Google Trends</p>
        <h3>{sentiment.google_trends_score ?? "N/A"}</h3>
        <p className="muted">Interest index</p>
      </div>
      <div className="metric-card">
        <p className="eyebrow">Avg Listing Age</p>
        <h3>{sentiment.avg_listing_age_days ?? "N/A"}</h3>
        <p className="muted">Days on market</p>
      </div>
      <div className="metric-card wide">
        <p className="eyebrow">Listing Staleness</p>
        <h3>{staleRatio}</h3>
        <p className="muted">
          Share of observed asks that have been sitting long enough to count as stale.
        </p>
      </div>
      <div className="metric-card wide">
        <p className="eyebrow">Recent Reddit Posts</p>
        {sentiment.reddit_posts.length ? (
          <div className="reddit-list">
            {sentiment.reddit_posts.map((post) => (
              <a
                className="reddit-row"
                key={`${post.url}-${post.created_utc}`}
                href={post.url}
                target="_blank"
                rel="noreferrer"
              >
                <div>
                  <p className="activity-title">{post.title}</p>
                  <p className="muted">
                    r/{post.subreddit ?? "unknown"}
                    {post.author ? ` · u/${post.author}` : ""}
                  </p>
                </div>
                <div className="activity-meta">
                  <strong>{post.score ?? 0} score</strong>
                  <span>{post.num_comments ?? 0} comments</span>
                  <span>{formatRelativeDate(post.created_utc)}</span>
                </div>
              </a>
            ))}
          </div>
        ) : (
          <div className="empty-panel compact">No recent Reddit posts captured for this card.</div>
        )}
      </div>
    </div>
  );
}


function MarketActivityPanel({
  listings,
  trades
}: {
  listings: ActiveListing[];
  trades: TradePoint[];
}) {
  return (
    <div className="activity-grid">
      <div>
        <div className="panel-header activity-header">
          <div>
            <p className="eyebrow">Active Listings</p>
            <h3>Live market rows</h3>
          </div>
          <p className="muted">{listings.length} visible listings</p>
        </div>
        {listings.length ? (
          <div className="activity-list">
            {listings.map((listing) => (
              <a
                className="activity-row"
                key={`${listing.source}-${listing.url ?? listing.title}-${listing.price}`}
                href={listing.url ?? undefined}
                target={listing.url ? "_blank" : undefined}
                rel={listing.url ? "noreferrer" : undefined}
              >
                <div>
                  <p className="activity-title">{listing.title}</p>
                  <p className="muted">
                    {listing.source} · {listing.listing_type === "ask" ? "Ask" : "Auction"}
                    {listing.bid_count ? ` · ${listing.bid_count} bids` : ""}
                  </p>
                </div>
                <div className="activity-meta">
                  <strong>{formatCurrency(listing.price)}</strong>
                  <span>{formatRelativeDate(listing.observed_at)}</span>
                </div>
              </a>
            ))}
          </div>
        ) : (
          <div className="empty-panel compact">No active listings observed.</div>
        )}
      </div>

      <div>
        <div className="panel-header activity-header">
          <div>
            <p className="eyebrow">Recent Sales</p>
            <h3>Completed trades</h3>
          </div>
          <p className="muted">{trades.length} observed trades</p>
        </div>
        {trades.length ? (
          <div className="activity-list">
            {trades.slice().reverse().map((trade) => (
              <a
                className="activity-row"
                key={`${trade.source}-${trade.sold_at}-${trade.price}`}
                href={trade.url ?? undefined}
                target={trade.url ? "_blank" : undefined}
                rel={trade.url ? "noreferrer" : undefined}
              >
                <div>
                  <p className="activity-title">{trade.title}</p>
                  <p className="muted">{trade.source}</p>
                </div>
                <div className="activity-meta">
                  <strong>{formatCurrency(trade.price)}</strong>
                  <span>{formatRelativeDate(trade.sold_at)}</span>
                </div>
              </a>
            ))}
          </div>
        ) : (
          <div className="empty-panel compact">No completed trades observed.</div>
        )}
      </div>
    </div>
  );
}


export function Dashboard() {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<InstrumentSummary[]>([]);
  const [selected, setSelected] = useState<InstrumentSummary | null>(null);
  const [summary, setSummary] = useState<MarketSummary | null>(null);
  const [orderBook, setOrderBook] = useState<OrderBook | null>(null);
  const [listings, setListings] = useState<ActiveListing[]>([]);
  const [trades, setTrades] = useState<TradePoint[]>([]);
  const [sentiment, setSentiment] = useState<SentimentSnapshot | null>(null);
  const [searchLoading, setSearchLoading] = useState(true);
  const [detailsLoading, setDetailsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const handle = window.setTimeout(async () => {
      setSearchLoading(true);
      try {
        const nextResults = await searchInstruments(query);
        setResults(nextResults);
        setSelected((current) => {
          if (current && nextResults.some((result) => result.id === current.id)) {
            return current;
          }
          return nextResults[0] ?? null;
        });
      } catch (nextError) {
        setError(nextError instanceof Error ? nextError.message : "Search failed");
      } finally {
        setSearchLoading(false);
      }
    }, 250);
    return () => window.clearTimeout(handle);
  }, [query]);

  useEffect(() => {
    if (!selected) {
      setSummary(null);
      setOrderBook(null);
      setListings([]);
      setTrades([]);
      setSentiment(null);
      return;
    }

    let cancelled = false;
    const selectedInstrumentId = selected.id;
    const selectedCardId = selected.card_id;
    async function loadDetails() {
      setDetailsLoading(true);
      setError(null);
      try {
        const [nextSummary, nextOrderBook, nextListings, nextTrades, nextSentiment] = await Promise.all([
          getMarketSummary(selectedInstrumentId),
          getOrderBook(selectedInstrumentId),
          getListings(selectedInstrumentId),
          getTrades(selectedInstrumentId),
          getSentiment(selectedCardId)
        ]);
        if (cancelled) {
          return;
        }
        setSummary(nextSummary);
        setOrderBook(nextOrderBook);
        setListings(nextListings);
        setTrades(nextTrades);
        setSentiment(nextSentiment);
      } catch (nextError) {
        if (!cancelled) {
          setError(nextError instanceof Error ? nextError.message : "Failed to load instrument");
        }
      } finally {
        if (!cancelled) {
          setDetailsLoading(false);
        }
      }
    }

    void loadDetails();
    return () => {
      cancelled = true;
    };
  }, [selected]);

  return (
    <main className="page-grid">
      <section className="hero">
        <div>
          <p className="eyebrow">Proof of Concept</p>
          <h2>Track graded Pokemon cards with price, liquidity, and sentiment context.</h2>
          <p className="muted">
            The selector only surfaces observed instruments. Sentiment stays card-level while pricing stays PSA instrument-level.
          </p>
        </div>
        <div className="search-panel">
          <label className="search-label" htmlFor="instrument-search">
            Search instrument
          </label>
          <input
            id="instrument-search"
            className="search-input"
            placeholder="Charizard, Lugia, Neo Genesis, PSA 10..."
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
          <div className="search-results">
            {searchLoading ? (
              <div className="empty-panel compact">Loading observed instruments...</div>
            ) : results.length ? (
              results.map((result) => (
                <button
                  type="button"
                  key={result.id}
                  className={`search-result ${selected?.id === result.id ? "active" : ""}`}
                  onClick={() => setSelected(result)}
                >
                  {result.label}
                </button>
              ))
            ) : (
              <div className="empty-panel compact">No observed instruments match that query.</div>
            )}
          </div>
        </div>
      </section>

      {error ? <div className="error-banner">{error}</div> : null}

      <section className="summary-grid">
        <div className="summary-card highlight">
          <p className="eyebrow">Selected Instrument</p>
          <h3>{selected?.label ?? "Choose an instrument"}</h3>
          <p className="muted">
            {detailsLoading ? "Loading market data..." : "Top-of-book and sentiment update after selection."}
          </p>
        </div>
        <div className="summary-card">
          <p className="eyebrow">Best Bid</p>
          <h3>{formatCurrency(summary?.best_bid)}</h3>
          <p className="muted">{summary?.bid_count ?? 0} bid-side listings</p>
        </div>
        <div className="summary-card">
          <p className="eyebrow">Best Ask</p>
          <h3>{formatCurrency(summary?.best_ask)}</h3>
          <p className="muted">{summary?.ask_count ?? 0} active asks</p>
        </div>
        <div className="summary-card">
          <p className="eyebrow">Last Trade</p>
          <h3>{formatCurrency(summary?.last_trade?.price)}</h3>
          <p className="muted">{formatRelativeDate(summary?.last_trade?.sold_at)}</p>
        </div>
        <div className="summary-card">
          <p className="eyebrow">Spread</p>
          <h3>{formatCurrency(summary?.spread)}</h3>
          <p className="muted">Visible gap between best bid and ask</p>
        </div>
      </section>

      <section className="content-grid">
        <div className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Order Book</p>
              <h3>Observed liquidity</h3>
            </div>
            <p className="muted">{formatRelativeDate(summary?.last_updated_at)}</p>
          </div>
          <OrderBookTable orderBook={orderBook} />
        </div>

        <div className="panel">
          <div className="panel-header">
            <div>
              <p className="eyebrow">Card Sentiment</p>
              <h3>{selected ? `${selected.name} pulse` : "Select a card"}</h3>
            </div>
            <p className="muted">Card-level only</p>
          </div>
          <SentimentPanel sentiment={sentiment} />
        </div>
      </section>

      <section className="panel">
        <TradeHistoryChart trades={trades} />
      </section>

      <section className="panel">
        <MarketActivityPanel listings={listings} trades={trades} />
      </section>
    </main>
  );
}
