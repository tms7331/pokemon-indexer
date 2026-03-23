export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";


export type InstrumentSummary = {
  id: number;
  card_id: number;
  slug: string;
  name: string;
  set_name: string;
  card_number: string;
  variant: string;
  grader: string;
  grade: number;
  label: string;
  image_url?: string | null;
};

export type MarketSummary = {
  instrument: InstrumentSummary;
  best_bid: number | null;
  best_ask: number | null;
  spread: number | null;
  ask_count: number;
  bid_count: number;
  last_updated_at: string | null;
  last_trade:
    | {
        price: number;
        sold_at: string;
        source: string;
      }
    | null;
};

export type OrderBook = {
  bids: Array<{ price: number; count: number }>;
  asks: Array<{ price: number; count: number }>;
};

export type ActiveListing = {
  source: string;
  title: string;
  listing_type: string;
  price: number;
  observed_at: string;
  bid_count?: number | null;
  url?: string | null;
};

export type TradePoint = {
  source: string;
  title: string;
  price: number;
  sold_at: string;
  url?: string | null;
};

export type SentimentSnapshot = {
  card: {
    id: number;
    slug: string;
    name: string;
    set_name: string;
    card_number: string;
    variant: string;
  };
  observed_at: string | null;
  reddit_mentions_7d: number | null;
  reddit_score_7d: number | null;
  google_trends_score: number | null;
  avg_listing_age_days: number | null;
  stale_listing_ratio: number | null;
  reddit_posts: Array<{
    title: string;
    subreddit?: string | null;
    author?: string | null;
    score?: number | null;
    num_comments?: number | null;
    created_utc: string;
    url: string;
  }>;
};

export type ReviewCandidate = {
  id: number;
  slug: string;
  name: string;
  set_name: string;
  card_number: string;
  variant: string;
  label: string;
};

export type ReviewItem = {
  id: number;
  source: string;
  external_id?: string | null;
  raw_title: string;
  raw_url?: string | null;
  observed_grade?: number | null;
  notes?: string | null;
  created_at: string;
  candidates: ReviewCandidate[];
};


async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  const headers = new Headers(init?.headers);
  if (init?.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      cache: "no-store",
      ...init,
      headers
    });
  } catch (error) {
    throw new Error(`Failed to reach backend at ${API_BASE_URL}.`);
  }

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Request failed: ${response.status}`);
  }
  return response.json() as Promise<T>;
}


export function searchInstruments(query: string) {
  const params = new URLSearchParams();
  if (query.trim()) {
    params.set("q", query.trim());
  }
  params.set("limit", "12");
  return fetchJson<InstrumentSummary[]>(`/api/instruments/search?${params.toString()}`);
}


export function getMarketSummary(instrumentId: number) {
  return fetchJson<MarketSummary>(`/api/instruments/${instrumentId}/summary`);
}


export function getOrderBook(instrumentId: number) {
  return fetchJson<OrderBook>(`/api/instruments/${instrumentId}/order-book`);
}


export function getListings(instrumentId: number) {
  return fetchJson<ActiveListing[]>(`/api/instruments/${instrumentId}/listings`);
}


export function getTrades(instrumentId: number) {
  return fetchJson<TradePoint[]>(`/api/instruments/${instrumentId}/trades`);
}


export function getSentiment(cardId: number) {
  return fetchJson<SentimentSnapshot>(`/api/cards/${cardId}/sentiment`);
}


export function listReviewItems() {
  return fetchJson<ReviewItem[]>("/api/review/ambiguous-listings");
}


export function resolveReviewItem(matchId: number, cardId: number, grade: number) {
  return fetchJson(`/api/review/ambiguous-listings/${matchId}/resolve`, {
    method: "POST",
    body: JSON.stringify({ card_id: cardId, grade })
  });
}


export function formatCurrency(value: number | null | undefined) {
  if (value === null || value === undefined) {
    return "N/A";
  }
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0
  }).format(value);
}


export function formatRelativeDate(value: string | null | undefined) {
  if (!value) {
    return "N/A";
  }
  return new Date(value).toLocaleString();
}
