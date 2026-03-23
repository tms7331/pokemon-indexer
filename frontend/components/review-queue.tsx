"use client";

import { useEffect, useState } from "react";

import { listReviewItems, resolveReviewItem, type ReviewItem } from "../lib/api";


export function ReviewQueue() {
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function load() {
    setLoading(true);
    setError(null);
    try {
      const nextItems = await listReviewItems();
      setItems(nextItems);
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Failed to load review queue");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  async function handleResolve(item: ReviewItem, cardId: number) {
    try {
      await resolveReviewItem(item.id, cardId, item.observed_grade ?? 10);
      await load();
    } catch (nextError) {
      setError(nextError instanceof Error ? nextError.message : "Failed to resolve review item");
    }
  }

  return (
    <main className="page-grid">
      <section className="hero compact-hero">
        <div>
          <p className="eyebrow">Manual Review Queue</p>
          <h2>Resolve ambiguous source listings before they pollute the market data.</h2>
          <p className="muted">
            v1 uses a simple candidate-based workflow. Resolutions upsert the chosen PSA instrument and close the queue item.
          </p>
        </div>
      </section>

      {error ? <div className="error-banner">{error}</div> : null}

      <section className="panel">
        <div className="panel-header">
          <div>
            <p className="eyebrow">Open Items</p>
            <h3>{loading ? "Loading..." : `${items.length} unresolved listings`}</h3>
          </div>
          <button className="secondary-button" type="button" onClick={() => void load()}>
            Refresh
          </button>
        </div>

        {loading ? (
          <div className="empty-panel">Loading ambiguous listings...</div>
        ) : items.length ? (
          <div className="review-list">
            {items.map((item) => (
              <article className="review-card" key={item.id}>
                <div className="review-card-header">
                  <div>
                    <p className="eyebrow">{item.source}</p>
                    <h4>{item.raw_title}</h4>
                  </div>
                  <span className="review-grade">PSA {item.observed_grade ?? "?"}</span>
                </div>
                <p className="muted">{item.notes}</p>
                {item.raw_url ? (
                  <a href={item.raw_url} target="_blank" rel="noreferrer" className="review-link">
                    Open raw listing
                  </a>
                ) : null}
                <div className="candidate-list">
                  {item.candidates.map((candidate) => (
                    <button
                      type="button"
                      key={candidate.id}
                      className="candidate-button"
                      onClick={() => void handleResolve(item, candidate.id)}
                    >
                      Resolve as {candidate.label}
                    </button>
                  ))}
                </div>
              </article>
            ))}
          </div>
        ) : (
          <div className="empty-panel">No ambiguous listings are waiting for review.</div>
        )}
      </section>
    </main>
  );
}
