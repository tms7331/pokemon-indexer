# Collector Crypt integration note

## Current status
Deferred after initial planning pass.

## Why it is deferred
- Collector Crypt is a niche storefront source with lower immediate leverage than eBay for the proof of concept.
- The normalization challenge is similar to other storefront scrapes: noisy titles, uneven variant labeling, and no native bid-side data.

## Recommended next step
- Add this only after the ambiguous-match workflow is proven against eBay and one more ask-side source.
- Reuse the same parse-review-resolve loop instead of inventing source-specific one-offs.
