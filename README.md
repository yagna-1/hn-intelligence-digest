# HN Intelligence Digest

A ranked JSON digest of Hacker News stories for technical founders and engineers.

## Quick start

```bash
cd hn-intelligence-digest
pip install -r requirements.txt
cp .env.example .env   # add your OpenAI API key
python main.py
python -m unittest tests/test_core.py -v
```

Output: `digest.json`

## What it does

1. Fetches HN front page + `/newest` via Algolia API (no browser automation)
2. Filters noise (jobs, low-signal threads) and low-engagement stories
3. Deduplicates by canonical URL and title similarity
4. Scores relevance with one batched `gpt-4o-mini` call (~$0.001/run)
5. Ranks by composite score and outputs themes

## Budget

Each run uses ~2–3K tokens (~$0.001). A hard cap of **$1.00** is enforced in config.

## Project structure

```
main.py
digest.json          # example output (regenerate before submit)
DESIGN_NOTE.md
src/
  fetcher.py         # HN Algolia: front_page + newest + recent
  filters.py         # noise removal
  deduplicator.py    # URL + title dedup
  analyzer.py        # OpenAI structured analysis
  theme_detector.py
  pipeline.py
tests/
  test_core.py
```

## Configuration

See `src/config.py` for thresholds (`min_score`, `min_comments`, `min_relevance_score`, `max_budget_usd`).
