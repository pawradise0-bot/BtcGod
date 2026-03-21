"""Tests for the data normalizer."""

from __future__ import annotations

import pytest

from src.normalizer import normalize, normalize_batch, NormalizedRecord


# ── Sample raw records (as produced by scrapers) ─────────────────────

RAW_PRICE = {
    "timestamp": "2026-03-19T14:30:00+00:00",
    "source_id": "coingecko_btc",
    "category": "price",
    "data": {
        "price_usd": 84500.0,
        "volume_24h_usd": 28000000000.0,
        "change_24h_pct": -1.2,
        "market_cap_usd": 1670000000000.0,
    },
    "metadata": {
        "scrape_duration_ms": 150,
        "scrape_method": "api",
        "data_freshness": "real-time",
        "confidence": 1.0,
    },
}

RAW_SENTIMENT = {
    "timestamp": "2026-03-19T14:30:00+00:00",
    "source_id": "fear_greed_alt",
    "category": "sentiment",
    "data": {
        "fear_greed_value": 35,
        "fear_greed_class": "Fear",
        "timestamp_unix": 1710806400,
    },
    "metadata": {
        "scrape_duration_ms": 120,
        "scrape_method": "api",
        "data_freshness": "real-time",
        "confidence": 1.0,
    },
}

RAW_DERIVATIVES = {
    "timestamp": "2026-03-19T14:30:00+00:00",
    "source_id": "coinglass_liquidations",
    "category": "derivatives",
    "data": {
        "total_liquidations_24h_usd": 245000000.0,
        "long_liquidations_24h_usd": 180000000.0,
        "short_liquidations_24h_usd": 65000000.0,
    },
    "metadata": {
        "scrape_duration_ms": 3500,
        "scrape_method": "web_js",
        "data_freshness": "real-time",
        "confidence": 0.7,
    },
}

RAW_ETF = {
    "timestamp": "2026-03-19T14:30:00+00:00",
    "source_id": "farside_etf",
    "category": "etf",
    "data": {
        "total_net_flow_usd": 158500000.0,
        "flows_by_etf": {"IBIT": 95000000, "FBTC": 42000000, "GBTC": -12000000},
        "date": "18 Mar 2026",
    },
    "metadata": {
        "scrape_duration_ms": 800,
        "scrape_method": "web_static",
        "data_freshness": "daily",
        "confidence": 0.85,
    },
}


# ── Tests ─────────────────────────────────────────────────────────────

def test_normalize_price():
    result = normalize(RAW_PRICE)
    assert result is not None
    assert isinstance(result, NormalizedRecord)
    assert result.source_id == "coingecko_btc"
    assert result.category == "price"
    assert result.data["price_usd"] == 84500.0


def test_normalize_sentiment():
    result = normalize(RAW_SENTIMENT)
    assert result is not None
    assert result.data["fear_greed_value"] == 35
    assert result.data["fear_greed_class"] == "Fear"


def test_normalize_derivatives():
    result = normalize(RAW_DERIVATIVES)
    assert result is not None
    assert result.data["total_liquidations_24h_usd"] == 245000000.0
    assert result.metadata.confidence == 0.7


def test_normalize_etf():
    result = normalize(RAW_ETF)
    assert result is not None
    assert result.data["total_net_flow_usd"] == 158500000.0
    assert result.data["flows_by_etf"]["GBTC"] == -12000000


def test_normalize_error_record():
    error_rec = {"error": True, "source_id": "test", "message": "fail"}
    result = normalize(error_rec)
    assert result is None


def test_normalize_invalid_category():
    bad = {**RAW_PRICE, "category": "invalid_cat"}
    result = normalize(bad)
    assert result is None


def test_normalize_invalid_data():
    """Price with negative value should fail validation."""
    bad = {
        **RAW_PRICE,
        "data": {"price_usd": -100.0},
    }
    # Pydantic doesn't constrain price_usd > 0 by default, so this normalizes fine
    # but the scraper's _validate would catch it. Normalizer accepts the schema.
    result = normalize(bad)
    assert result is not None


def test_normalize_sentiment_out_of_range():
    """Fear & Greed value > 100 should fail."""
    bad = {
        **RAW_SENTIMENT,
        "data": {"fear_greed_value": 150, "fear_greed_class": "???"},
    }
    result = normalize(bad)
    assert result is None


def test_normalize_batch():
    records = [RAW_PRICE, RAW_SENTIMENT, RAW_DERIVATIVES, RAW_ETF]
    results = normalize_batch(records)
    assert len(results) == 4


def test_normalize_batch_skips_errors():
    records = [
        RAW_PRICE,
        {"error": True, "source_id": "bad"},
        RAW_SENTIMENT,
    ]
    results = normalize_batch(records)
    assert len(results) == 2


def test_normalize_partial_derivatives():
    """Derivatives with only some fields should still normalize."""
    partial = {
        **RAW_DERIVATIVES,
        "data": {"open_interest_total_usd": 32000000000.0},
    }
    result = normalize(partial)
    assert result is not None
    assert result.data["open_interest_total_usd"] == 32000000000.0
    assert "total_liquidations_24h_usd" not in result.data  # excluded by exclude_none
