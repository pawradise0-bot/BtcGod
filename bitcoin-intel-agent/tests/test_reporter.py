"""Tests for the report generator."""

from __future__ import annotations

import pytest
from pathlib import Path

from src.normalizer import normalize
from src.storage import Storage
from src.reporter import ReportGenerator, _fmt_money, _fmt_pct


# ── Utility tests ─────────────────────────────────────────────────────

class TestFmtMoney:
    def test_billions(self):
        assert _fmt_money(32_100_000_000) == "+$32.1B"

    def test_millions(self):
        assert _fmt_money(245_000_000) == "+$245M"

    def test_negative(self):
        assert _fmt_money(-12_000_000) == "-$12M"

    def test_thousands(self):
        assert _fmt_money(1_500) == "+$1.5K"

    def test_none(self):
        assert _fmt_money(None) == "N/A"

    def test_zero(self):
        assert _fmt_money(0) == "+$0"


class TestFmtPct:
    def test_positive(self):
        assert _fmt_pct(2.5) == "+2.50%"

    def test_negative(self):
        assert _fmt_pct(-1.2) == "-1.20%"

    def test_none(self):
        assert _fmt_pct(None) == "N/A"


# ── Report Generator tests ───────────────────────────────────────────

def _make_raw(source_id, category, data, ts="2026-03-19T14:30:00+00:00"):
    return {
        "timestamp": ts,
        "source_id": source_id,
        "category": category,
        "data": data,
        "metadata": {"scrape_duration_ms": 100, "scrape_method": "api",
                      "data_freshness": "real-time", "confidence": 1.0},
    }


@pytest.fixture
def tmp_db(tmp_path):
    return tmp_path / "test_report.db"


async def _populate_storage(storage):
    """Insert sample data for all categories."""
    records = [
        _make_raw("coingecko_btc", "price", {
            "price_usd": 84500.0, "volume_24h_usd": 28e9,
            "change_24h_pct": -1.2, "market_cap_usd": 1.67e12,
        }),
        _make_raw("fear_greed_alt", "sentiment", {
            "fear_greed_value": 35, "fear_greed_class": "Fear",
        }),
        _make_raw("coinglass_liquidations", "derivatives", {
            "total_liquidations_24h_usd": 245e6,
            "long_liquidations_24h_usd": 180e6,
            "short_liquidations_24h_usd": 65e6,
        }),
        _make_raw("coinglass_oi", "derivatives", {
            "open_interest_total_usd": 32e9,
            "open_interest_change_24h_pct": 2.5,
        }),
        _make_raw("coinglass_funding", "derivatives", {
            "funding_rate_avg": 0.0045, "long_short_ratio": 1.15,
        }),
        _make_raw("farside_etf", "etf", {
            "total_net_flow_usd": 158.5e6,
            "flows_by_etf": {"IBIT": 95e6, "FBTC": 42e6, "GBTC": -12e6, "ARKB": 25e6},
            "date": "18 Mar 2026",
        }),
    ]
    from src.normalizer import normalize_batch
    normalized = normalize_batch(records)
    await storage.save_batch(normalized)


@pytest.mark.asyncio
async def test_generate_full_report(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()
    await _populate_storage(storage)

    gen = ReportGenerator(storage)
    report = await gen.generate()

    # Structure checks
    assert "report_id" in report
    assert report["report_id"].startswith("BTC-INTEL-")
    assert "generated_at" in report
    assert "market_snapshot" in report
    assert "derivatives_overview" in report
    assert "institutional_flow" in report
    assert "alerts" in report
    assert "summary" in report

    # Market snapshot
    ms = report["market_snapshot"]
    assert ms["price_usd"] == 84500.0
    assert ms["fear_greed"] == 35
    assert ms["fear_greed_class"] == "Fear"

    # Derivatives
    deriv = report["derivatives_overview"]
    assert deriv["total_liquidations_24h"] == "+$245M"
    assert deriv["dominant_liquidation_side"] == "longs"

    # ETF
    etf = report["institutional_flow"]
    assert etf["etf_net_flow_today"] == "+$158M"
    assert "IBIT" in etf["top_inflow"]

    # Summary
    assert "84,500" in report["summary"]
    assert "Fear" in report["summary"]

    await storage.close()


@pytest.mark.asyncio
async def test_generate_alerts_fear(tmp_db):
    """Test alert generation for extreme fear."""
    storage = Storage(tmp_db)
    await storage.connect()

    raw = _make_raw("fear_greed_alt", "sentiment", {"fear_greed_value": 15, "fear_greed_class": "Extreme Fear"})
    record = normalize(raw)
    assert record is not None
    await storage.save(record)

    gen = ReportGenerator(storage)
    report = await gen.generate()

    assert len(report["alerts"]) >= 1
    assert any(a["level"] == "CRITICAL" for a in report["alerts"])
    assert any("Extreme Fear" in a["message"] for a in report["alerts"])

    await storage.close()


@pytest.mark.asyncio
async def test_generate_alerts_greed(tmp_db):
    """Test alert generation for extreme greed."""
    storage = Storage(tmp_db)
    await storage.connect()

    raw = _make_raw("fear_greed_alt", "sentiment", {"fear_greed_value": 90, "fear_greed_class": "Extreme Greed"})
    record = normalize(raw)
    assert record is not None
    await storage.save(record)

    gen = ReportGenerator(storage)
    report = await gen.generate()

    assert any(a["level"] == "CRITICAL" for a in report["alerts"])

    await storage.close()


@pytest.mark.asyncio
async def test_save_report_to_file(tmp_db, tmp_path):
    storage = Storage(tmp_db)
    await storage.connect()
    await _populate_storage(storage)

    gen = ReportGenerator(storage)
    report = await gen.generate()

    output_dir = tmp_path / "reports"
    filepath = await gen.save_report(report, output_dir)

    assert filepath.exists()
    assert filepath.suffix == ".json"
    assert filepath.name.startswith("BTC-INTEL-")

    await storage.close()


@pytest.mark.asyncio
async def test_report_to_markdown(tmp_db):
    storage = Storage(tmp_db)
    await storage.connect()
    await _populate_storage(storage)

    gen = ReportGenerator(storage)
    report = await gen.generate()
    md = gen.report_to_markdown(report)

    assert "# Bitcoin Intel Report" in md
    assert "## Market Snapshot" in md
    assert "## Derivatives" in md
    assert "## ETF Flows" in md
    assert "84,500" in md

    await storage.close()


@pytest.mark.asyncio
async def test_report_empty_db(tmp_db):
    """Report from empty database should produce valid structure with N/A."""
    storage = Storage(tmp_db)
    await storage.connect()

    gen = ReportGenerator(storage)
    report = await gen.generate()

    assert report["market_snapshot"]["price_usd"] is None
    assert report["market_snapshot"]["fear_greed"] is None
    assert report["derivatives_overview"]["total_liquidations_24h"] == "N/A"
    assert report["institutional_flow"]["etf_net_flow_today"] == "N/A"

    await storage.close()
