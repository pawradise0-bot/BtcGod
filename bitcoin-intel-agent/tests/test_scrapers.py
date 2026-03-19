"""Tests for Tier 1 scrapers: Fear & Greed and CoinGecko."""

from __future__ import annotations

import pytest
import httpx
import respx

from src.scrapers.fear_greed import FearGreedScraper
from src.scrapers.coingecko import CoinGeckoScraper


# ── Fear & Greed Tests ────────────────────────────────────────────────

MOCK_FNG_RESPONSE = {
    "name": "Fear and Greed Index",
    "data": [
        {
            "value": "35",
            "value_classification": "Fear",
            "timestamp": "1710806400",
            "time_until_update": "12345",
        }
    ],
    "metadata": {"error": None},
}


@pytest.mark.asyncio
@respx.mock
async def test_fear_greed_scrape_success():
    """Test successful Fear & Greed scrape returns normalized data."""
    respx.get("https://api.alternative.me/fng/").mock(
        return_value=httpx.Response(200, json=MOCK_FNG_RESPONSE)
    )

    scraper = FearGreedScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["source_id"] == "fear_greed_alt"
    assert result["category"] == "sentiment"
    assert result["data"]["fear_greed_value"] == 35
    assert result["data"]["fear_greed_class"] == "Fear"
    assert result["metadata"]["scrape_method"] == "api"
    assert result["metadata"]["confidence"] == 1.0


@pytest.mark.asyncio
@respx.mock
async def test_fear_greed_invalid_data():
    """Test Fear & Greed scraper handles invalid data gracefully."""
    respx.get("https://api.alternative.me/fng/").mock(
        return_value=httpx.Response(200, json={"data": []})
    )

    scraper = FearGreedScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result.get("error") is True


@pytest.mark.asyncio
@respx.mock
async def test_fear_greed_timeout_retry():
    """Test Fear & Greed scraper retries on timeout."""
    route = respx.get("https://api.alternative.me/fng/")
    route.side_effect = [
        httpx.ConnectTimeout("timeout"),
        httpx.Response(200, json=MOCK_FNG_RESPONSE),
    ]

    scraper = FearGreedScraper()
    scraper.retry_delay_base = 0.01  # Speed up test
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["data"]["fear_greed_value"] == 35


# ── CoinGecko Tests ──────────────────────────────────────────────────

MOCK_COINGECKO_RESPONSE = {
    "bitcoin": {
        "usd": 84500.0,
        "usd_24h_vol": 28000000000.0,
        "usd_24h_change": -1.2,
        "usd_market_cap": 1670000000000.0,
    }
}


@pytest.mark.asyncio
@respx.mock
async def test_coingecko_scrape_success():
    """Test successful CoinGecko scrape returns normalized data."""
    respx.get("https://api.coingecko.com/api/v3/simple/price").mock(
        return_value=httpx.Response(200, json=MOCK_COINGECKO_RESPONSE)
    )

    scraper = CoinGeckoScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["source_id"] == "coingecko_btc"
    assert result["category"] == "price"
    assert result["data"]["price_usd"] == 84500.0
    assert result["data"]["volume_24h_usd"] == 28000000000.0
    assert result["data"]["change_24h_pct"] == -1.2
    assert result["data"]["market_cap_usd"] == 1670000000000.0


@pytest.mark.asyncio
@respx.mock
async def test_coingecko_missing_bitcoin_key():
    """Test CoinGecko scraper handles missing bitcoin key."""
    respx.get("https://api.coingecko.com/api/v3/simple/price").mock(
        return_value=httpx.Response(200, json={"ethereum": {"usd": 3000}})
    )

    scraper = CoinGeckoScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result.get("error") is True


@pytest.mark.asyncio
@respx.mock
async def test_coingecko_all_retries_fail():
    """Test CoinGecko returns None when all retries exhausted."""
    respx.get("https://api.coingecko.com/api/v3/simple/price").mock(
        side_effect=httpx.ConnectTimeout("timeout")
    )

    scraper = CoinGeckoScraper()
    scraper.max_retries = 2
    scraper.retry_delay_base = 0.01
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is None
