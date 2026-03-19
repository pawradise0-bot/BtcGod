"""Tests for the alert system."""

from __future__ import annotations

import pytest

from src.alerts import AlertEngine, Alert, AlertLevel


# ── Config for tests ──────────────────────────────────────────────────

TEST_CONFIG = {
    "alerts": {
        "fear_greed_extreme_fear": 20,
        "fear_greed_extreme_greed": 80,
        "liquidation_spike_usd": 500_000_000,
        "etf_large_inflow_usd": 300_000_000,
        "etf_large_outflow_usd": -200_000_000,
    }
}


def _make_report(
    fear_greed: int | None = None,
    fg_class: str = "",
    change_24h: float | None = None,
    price: float | None = None,
    liq_total: float | None = None,
    etf_flow: float | None = None,
) -> dict:
    """Build a minimal report dict for alert testing."""
    report = {
        "market_snapshot": {
            "price_usd": price,
            "change_24h_pct": change_24h,
            "fear_greed": fear_greed,
            "fear_greed_class": fg_class,
        },
        "_raw_derivatives": {},
        "_raw_etf": {},
    }

    if liq_total is not None:
        report["_raw_derivatives"] = {
            "coinglass_liquidations": {
                "data": {"total_liquidations_24h_usd": liq_total}
            }
        }

    if etf_flow is not None:
        report["_raw_etf"] = {
            "farside_etf": {
                "data": {"total_net_flow_usd": etf_flow}
            }
        }

    return report


# ── Alert model tests ─────────────────────────────────────────────────

class TestAlertModel:
    def test_alert_to_dict(self):
        alert = Alert(AlertLevel.WARNING, "test", "test message", {"key": "val"})
        d = alert.to_dict()
        assert d["level"] == "WARNING"
        assert d["category"] == "test"
        assert d["message"] == "test message"
        assert d["data"] == {"key": "val"}
        assert "timestamp" in d

    def test_alert_repr(self):
        alert = Alert(AlertLevel.CRITICAL, "price", "BTC dump")
        assert "CRITICAL" in repr(alert)
        assert "price" in repr(alert)


# ── Sentiment alerts ──────────────────────────────────────────────────

class TestSentimentAlerts:
    def test_extreme_fear(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=15, fg_class="Extreme Fear")
        alerts = engine.evaluate(report)
        assert len(alerts) >= 1
        assert any(a.level == AlertLevel.CRITICAL and a.category == "sentiment" for a in alerts)

    def test_fear_zone(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=25, fg_class="Fear")
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.WARNING and a.category == "sentiment" for a in alerts)

    def test_extreme_greed(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=90, fg_class="Extreme Greed")
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.CRITICAL and a.category == "sentiment" for a in alerts)

    def test_greed_zone(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=75, fg_class="Greed")
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.WARNING and a.category == "sentiment" for a in alerts)

    def test_neutral_no_alert(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=50, fg_class="Neutral")
        alerts = engine.evaluate(report)
        assert not any(a.category == "sentiment" for a in alerts)

    def test_none_fear_greed(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(fear_greed=None)
        alerts = engine.evaluate(report)
        assert not any(a.category == "sentiment" for a in alerts)


# ── Price alerts ──────────────────────────────────────────────────────

class TestPriceAlerts:
    def test_major_dump(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(change_24h=-12.5, price=75000)
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.CRITICAL and a.category == "price" for a in alerts)

    def test_significant_pump(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(change_24h=7.0, price=92000)
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.WARNING and a.category == "price" for a in alerts)

    def test_normal_change(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(change_24h=-1.5, price=84000)
        alerts = engine.evaluate(report)
        assert not any(a.category == "price" for a in alerts)


# ── Liquidation alerts ────────────────────────────────────────────────

class TestLiquidationAlerts:
    def test_liquidation_spike(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(liq_total=750_000_000)
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.CRITICAL and a.category == "derivatives" for a in alerts)

    def test_normal_liquidations(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(liq_total=200_000_000)
        alerts = engine.evaluate(report)
        assert not any(a.category == "derivatives" for a in alerts)


# ── ETF alerts ────────────────────────────────────────────────────────

class TestETFAlerts:
    def test_large_inflow(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(etf_flow=400_000_000)
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.WARNING and a.category == "etf" for a in alerts)

    def test_large_outflow(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(etf_flow=-250_000_000)
        alerts = engine.evaluate(report)
        assert any(a.level == AlertLevel.CRITICAL and a.category == "etf" for a in alerts)

    def test_normal_flow(self):
        engine = AlertEngine(TEST_CONFIG)
        report = _make_report(etf_flow=50_000_000)
        alerts = engine.evaluate(report)
        assert not any(a.category == "etf" for a in alerts)


# ── History ───────────────────────────────────────────────────────────

class TestAlertHistory:
    def test_history_accumulates(self):
        engine = AlertEngine(TEST_CONFIG)
        engine.evaluate(_make_report(fear_greed=10, fg_class="Extreme Fear"))
        engine.evaluate(_make_report(change_24h=-15.0, price=70000))
        history = engine.get_history()
        assert len(history) >= 2

    def test_save_history(self, tmp_path):
        engine = AlertEngine(TEST_CONFIG)
        engine.evaluate(_make_report(fear_greed=10, fg_class="Extreme Fear"))
        filepath = engine.save_history(tmp_path)
        assert filepath.exists()
        assert filepath.suffix == ".json"


# ── Combined scenario ─────────────────────────────────────────────────

def test_combined_multiple_alerts():
    """Multiple conditions triggering simultaneously."""
    engine = AlertEngine(TEST_CONFIG)
    report = _make_report(
        fear_greed=12, fg_class="Extreme Fear",
        change_24h=-11.0, price=72000,
        liq_total=800_000_000,
        etf_flow=-300_000_000,
    )
    alerts = engine.evaluate(report)

    categories = {a.category for a in alerts}
    assert "sentiment" in categories
    assert "price" in categories
    assert "derivatives" in categories
    assert "etf" in categories
    assert len(alerts) == 4
