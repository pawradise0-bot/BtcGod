"""Tests for SQLite storage."""

from __future__ import annotations

import pytest
import tempfile
from pathlib import Path

from src.normalizer import normalize, NormalizedRecord
from src.storage import Storage


# ── Sample normalized records ─────────────────────────────────────────

def _make_record(source_id: str, category: str, data: dict, ts: str = "2026-03-19T14:30:00+00:00") -> NormalizedRecord:
    raw = {
        "timestamp": ts,
        "source_id": source_id,
        "category": category,
        "data": data,
        "metadata": {
            "scrape_duration_ms": 100,
            "scrape_method": "api",
            "data_freshness": "real-time",
            "confidence": 1.0,
        },
    }
    result = normalize(raw)
    assert result is not None
    return result


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test.db"


@pytest.mark.asyncio
async def test_connect_creates_db(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()
    assert tmp_db.exists()
    await storage.close()


@pytest.mark.asyncio
async def test_save_and_retrieve(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    record = _make_record(
        "coingecko_btc", "price",
        {"price_usd": 84500.0, "volume_24h_usd": 28e9, "change_24h_pct": -1.2, "market_cap_usd": 1.67e12}
    )
    row_id = await storage.save(record)
    assert row_id > 0

    results = await storage.get_latest_by_category("price")
    assert len(results) == 1
    assert results[0]["data"]["price_usd"] == 84500.0

    await storage.close()


@pytest.mark.asyncio
async def test_save_batch(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    records = [
        _make_record("coingecko_btc", "price", {"price_usd": 84500.0}),
        _make_record("fear_greed_alt", "sentiment", {"fear_greed_value": 35, "fear_greed_class": "Fear"}),
    ]
    count = await storage.save_batch(records)
    assert count == 2

    total = await storage.count()
    assert total == 2

    await storage.close()


@pytest.mark.asyncio
async def test_get_latest_by_source(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    r1 = _make_record("coingecko_btc", "price", {"price_usd": 84000.0}, ts="2026-03-19T10:00:00+00:00")
    r2 = _make_record("coingecko_btc", "price", {"price_usd": 84500.0}, ts="2026-03-19T14:00:00+00:00")
    await storage.save(r1)
    await storage.save(r2)

    results = await storage.get_latest_by_source("coingecko_btc", limit=1)
    assert len(results) == 1
    assert results[0]["data"]["price_usd"] == 84500.0

    await storage.close()


@pytest.mark.asyncio
async def test_get_latest_snapshot(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    await storage.save(_make_record("coingecko_btc", "price", {"price_usd": 84500.0}))
    await storage.save(_make_record("fear_greed_alt", "sentiment", {"fear_greed_value": 35, "fear_greed_class": "Fear"}))

    snapshot = await storage.get_latest_snapshot()
    assert "coingecko_btc" in snapshot
    assert "fear_greed_alt" in snapshot
    assert snapshot["coingecko_btc"]["data"]["price_usd"] == 84500.0

    await storage.close()


@pytest.mark.asyncio
async def test_cleanup(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    old = _make_record("coingecko_btc", "price", {"price_usd": 80000.0}, ts="2025-01-01T00:00:00+00:00")
    new = _make_record("coingecko_btc", "price", {"price_usd": 84500.0}, ts="2026-03-19T14:00:00+00:00")
    await storage.save(old)
    await storage.save(new)

    assert await storage.count() == 2
    deleted = await storage.cleanup(retention_days=30)
    assert deleted == 1
    assert await storage.count() == 1

    await storage.close()


@pytest.mark.asyncio
async def test_count_by_category(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()

    await storage.save(_make_record("coingecko_btc", "price", {"price_usd": 84500.0}))
    await storage.save(_make_record("coingecko_btc", "price", {"price_usd": 84600.0}))
    await storage.save(_make_record("fear_greed_alt", "sentiment", {"fear_greed_value": 35, "fear_greed_class": "Fear"}))

    assert await storage.count() == 3
    assert await storage.count("price") == 2
    assert await storage.count("sentiment") == 1

    await storage.close()
