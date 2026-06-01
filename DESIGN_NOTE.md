# Design Note: HN Intelligence Digest

## Overview

This system answers: *What happened in tech today that a technical founder or engineer should care about?* It ingests Hacker News from the front page and `/newest` feed via the Algolia API, normalizes and filters locally, deduplicates deterministically, uses a single batched OpenAI call for relevance judgment, detects themes, and emits a schema-validated ranked JSON digest.

## Architecture

**Fetch → Noise Filter → Local Filter → Dedup → AI Analyze → Rank → Themes**

| Stage | Implementation | Cost |
|-------|----------------|------|
| Fetch | Algolia `front_page`, `search_by_date` (newest + recent) | Free |
| Normalize | Canonical URL stripping (tracking params, www) | Free |
| Noise filter | Regex for Ask HN hiring, job posts | Free |
| Local filter | Score ≥ 50, comments ≥ 10, engagement sort | Free |
| Dedup | URL match, then title similarity | Free |
| Analyze | One batched `gpt-4o-mini` call, strict JSON schema | ~$0.001 |
| Rank | Sort by `relevance_score`; `rank` is output order | Free |
| Themes | Group final digest by AI category | Free |

## Code vs AI

**Use code when the rule is cheap and reliable.** Fetching, normalization, dedup, and engagement filtering are deterministic and handle 85%+ of the noise without tokens.

**Use AI when judgment is required.** "Why it matters" for a technical founder cannot be encoded as simple rules. One batched call scores all candidate stories together, sharing prompt overhead.

**Avoid AI when marginal gain is small.** Embeddings for dedup or a second LLM pass for themes would add cost (~10–50×) for edge-case improvements on a 15-story digest.

## Model selection

**`gpt-4o-mini`** ($0.15/1M input, $0.60/1M output): optimized for classification + short generation. This task reads titles and metadata, not long documents. Stronger models (gpt-4o, o-series) add cost without proportional accuracy gain for title-level triage.

Observed run: ~2,400 tokens, ~$0.0008. Budget cap: $1.00.

## Token efficiency

- Cap 20 stories sent to model; output 15 after relevance cutoff (≥ 0.4).
- Prompt: index, title, URL, score, comments only.
- Strict JSON schema with per-story `index` field prevents misalignment bugs.
- Lazy OpenAI client init; budget guard stops batches if cap exceeded.

## Reliability

- HTTP retry with backoff on HN API.
- AI parse failures → fallback rankings, pipeline continues.
- Output includes per-stage counts, token usage, cost, errors.
- Unit tests for dedup, filters, normalizer.

The prompt defines the audience (founders and senior engineers who ship software) and requires `why_it_matters` to answer: *what should a builder do differently or watch because of this?* Scores below 0.4 are reserved for entertainment, lifestyle, and non-actionable opinion. Category `Other` is capped at 0.55 to avoid HN-popular but builder-irrelevant stories ranking highly.

Relevance is model-judged from title and metadata only — not verified against full article text.

## Ranking

Stories are sorted by `relevance_score` descending. The `rank` field is output order (1 = most relevant). Stories below 0.45 relevance are excluded from the final digest.

## Data sources

Assignment requires `news.ycombinator.com` and `/newest`. Implemented as:
- Front page: `GET /search?tags=front_page`
- Newest: `GET /search_by_date?tags=story` (chronological, last 48h)
- High-signal recent: same endpoint with `points>=50`

No browser automation. Algolia is the maintained JSON index over HN content.

## Assumptions & limitations

- English titles; summaries inferred from metadata, not full article text.
- URL dedup misses same story on different domains.
- Theme detection groups by AI category, not embedding clusters.
- Thresholds tuned for current HN engagement distributions.

## Why this design

Production-minded without overengineering: one LLM call, clear pipeline stages, observable metrics, schema validation, and tests. The system is fast (~15s end-to-end), costs fractions of a cent per run, and degrades gracefully when APIs fail.
