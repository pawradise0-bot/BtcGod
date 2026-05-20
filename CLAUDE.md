# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This repo contains a **Bitcoin Market Intelligence Agent** — an automated Python scraping system that collects Bitcoin market data from multiple sources (derivatives, on-chain analytics, sentiment, ETF flows), normalizes it into a unified schema, and produces structured reports for trading decisions.

- **`bitcoin-intel-agent/`** — The runnable Python application
- **`bitcoin-agent-claude-code-spec.md`** — Full technical spec (architecture, data schemas, scheduling design)
- **`bitcoin-agent-sources.md`** — Registry of all target data sources with URLs and extraction targets

All development happens inside `bitcoin-intel-agent/`. Run all commands from that directory unless noted otherwise.

---

## Commands

### Setup

```bash
cd bitcoin-intel-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium          # required for JS-rendered sites (CoinGlass, CFGI)
cp config/.env.example config/.env  # then fill in API keys
```

### Run

```bash
# Run one full scrape cycle and print JSON to stdout
python -m src.main
```

### Tests

```bash
# Run all tests
pytest tests/

# Run a single test
pytest tests/test_scrapers.py::test_fear_greed_scrape_success

# Run with verbose output
pytest tests/ -v
```

Tests use `respx` to mock HTTP calls — no real network access needed.

---

## Architecture

```
Scheduler → Scraping Engine → Normalizer → Storage (SQLite) → Report Generator
```

### Data flow

1. `src/main.py` — entry point; instantiates scrapers, runs them concurrently, prints results as JSON
2. Each scraper inherits from `BaseScraper` (`src/scrapers/base.py`) which handles retry logic (exponential backoff), timeouts, and wraps raw data in the normalized envelope
3. Every scraper output follows this schema:
   ```json
   {
     "timestamp": "<ISO 8601 UTC>",
     "source_id": "<string>",
     "category": "derivatives | onchain | sentiment | etf | price",
     "data": { /* category-specific fields */ },
     "metadata": { "scrape_duration_ms", "scrape_method", "data_freshness", "confidence" }
   }
   ```
4. Storage, scheduling, reporting, and normalizer modules are **planned but not yet implemented**

### Scraper tiers

- **Tier 1 (implemented):** Free REST APIs — `FearGreedScraper` (Alternative.me), `CoinGeckoScraper`
- **Tier 2 (planned):** JS-rendered web scraping via Playwright — CoinGlass (liquidations, OI, funding rate), CFGI
- **Tier 2 (planned, static HTML):** BeautifulSoup — Farside ETF flows
- **Tier 1 with API keys (planned):** Whale Alert, CryptoQuant, Glassnode

### Configuration

- `config/config.yaml` — scheduling mode (`conservative`/`standard`/`aggressive`), storage settings, alert thresholds
- `config/sources.yaml` — data source registry (URL, auth, interval tier, category) consumed by future scheduler
- `config/.env` — API keys (never committed); loaded by `src/utils.py:load_config()` which merges env into the config dict

### Adding a new scraper

1. Create `src/scrapers/<name>.py` — subclass `BaseScraper`, set `name`, `source_id`, `category`, implement `_fetch()` and optionally `_validate()`
2. Export it from `src/scrapers/__init__.py`
3. Instantiate it in `src/main.py:run_once()`
4. Add mock-based tests in `tests/test_scrapers.py` using `respx` + `pytest-asyncio`

For JS-rendered sources, override `_scrape_method()` to return `"web_js"` and use Playwright inside `_fetch()` instead of the shared `httpx` client.

### `BaseScraper` contract

- `scrape()` — public method; handles retries, calls `_fetch()` → `_validate()` → `_build_normalized()`; returns `None` if all retries fail, or a fallback dict `{"error": True, ...}` on validation errors
- `_fetch()` — must be implemented; should use `await self._get_client()` for the shared `httpx.AsyncClient`
- `_validate()` — override to raise `ValueError` on bad data; fallback is triggered automatically
- Retry behavior: 3 attempts, base delay 2s doubling per attempt; retries on HTTP 429/5xx and network errors; non-retryable HTTP errors (4xx except 429) return fallback immediately

### Scheduling design (not yet implemented)

Three modes defined in spec: `conservative` (~5 runs/day), `standard` (~25 runs/day), `aggressive` (~100 runs/day). Sources are tagged with interval tiers (`critical`/`high`/`medium`/`low`) in `sources.yaml`. The scheduler should group sources by tier and run each group at its configured frequency.
