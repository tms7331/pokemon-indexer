# Walmart integration note

## Current status
Deferred after initial planning pass.

## Why it is deferred
- Walmart is an ask-side source only for this product.
- Product and marketplace pages are not structured around graded PSA card identity, so normalization quality will be weak without a title parser and review queue support.
- Reliable collection likely needs Browserbase or another browser automation layer rather than plain HTTP fetches.

## Recommended next step
- Use Browserbase-backed Playwright sessions for category and search result harvesting.
- Route low-confidence matches into the review queue rather than auto-linking them.
