"""Alert system — evaluates market conditions and triggers notifications."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from loguru import logger

from .utils import load_config, get_project_root


class AlertLevel:
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class Alert:
    """A single alert instance."""

    def __init__(self, level: str, category: str, message: str, data: dict | None = None):
        self.level = level
        self.category = category
        self.message = message
        self.data = data or {}
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "level": self.level,
            "category": self.category,
            "message": self.message,
            "data": self.data,
        }

    def __repr__(self) -> str:
        return f"Alert({self.level}, {self.category}: {self.message})"


class AlertEngine:
    """Evaluate report data against configurable thresholds and emit alerts."""

    def __init__(self, config: dict | None = None):
        self.config = config or load_config()
        thresholds = self.config.get("alerts", {})

        self.fg_extreme_fear = thresholds.get("fear_greed_extreme_fear", 20)
        self.fg_extreme_greed = thresholds.get("fear_greed_extreme_greed", 80)
        self.liq_spike_usd = thresholds.get("liquidation_spike_usd", 500_000_000)
        self.etf_large_inflow = thresholds.get("etf_large_inflow_usd", 300_000_000)
        self.etf_large_outflow = thresholds.get("etf_large_outflow_usd", -200_000_000)

        self._history: list[Alert] = []

    def evaluate(self, report: dict) -> list[Alert]:
        """Evaluate a report and return all triggered alerts."""
        alerts: list[Alert] = []

        alerts.extend(self._check_sentiment(report))
        alerts.extend(self._check_price(report))
        alerts.extend(self._check_liquidations(report))
        alerts.extend(self._check_etf_flows(report))

        self._history.extend(alerts)

        if alerts:
            logger.warning(f"AlertEngine: {len(alerts)} alert(s) triggered")
            for a in alerts:
                logger.warning(f"  [{a.level}] {a.category}: {a.message}")

        return alerts

    def _check_sentiment(self, report: dict) -> list[Alert]:
        alerts = []
        ms = report.get("market_snapshot", {})
        fg = ms.get("fear_greed")

        if fg is None:
            return alerts

        if fg <= self.fg_extreme_fear:
            alerts.append(Alert(
                AlertLevel.CRITICAL, "sentiment",
                f"Extreme Fear: Fear & Greed Index = {fg}/100",
                {"fear_greed": fg, "class": ms.get("fear_greed_class")},
            ))
        elif fg <= 30:
            alerts.append(Alert(
                AlertLevel.WARNING, "sentiment",
                f"Fear zone: Fear & Greed Index = {fg}/100",
                {"fear_greed": fg},
            ))
        elif fg >= self.fg_extreme_greed:
            alerts.append(Alert(
                AlertLevel.CRITICAL, "sentiment",
                f"Extreme Greed: Fear & Greed Index = {fg}/100",
                {"fear_greed": fg, "class": ms.get("fear_greed_class")},
            ))
        elif fg >= 70:
            alerts.append(Alert(
                AlertLevel.WARNING, "sentiment",
                f"Greed zone: Fear & Greed Index = {fg}/100",
                {"fear_greed": fg},
            ))

        return alerts

    def _check_price(self, report: dict) -> list[Alert]:
        alerts = []
        ms = report.get("market_snapshot", {})
        change = ms.get("change_24h_pct")

        if change is None:
            return alerts

        if abs(change) >= 10:
            direction = "pump" if change > 0 else "dump"
            alerts.append(Alert(
                AlertLevel.CRITICAL, "price",
                f"Major {direction}: BTC {change:+.1f}% in 24h",
                {"change_24h_pct": change, "price_usd": ms.get("price_usd")},
            ))
        elif abs(change) >= 5:
            direction = "pump" if change > 0 else "dump"
            alerts.append(Alert(
                AlertLevel.WARNING, "price",
                f"Significant {direction}: BTC {change:+.1f}% in 24h",
                {"change_24h_pct": change, "price_usd": ms.get("price_usd")},
            ))

        return alerts

    def _check_liquidations(self, report: dict) -> list[Alert]:
        alerts = []
        # We need raw data for this check; report has formatted strings.
        # Use the snapshot data if available.
        deriv = report.get("_raw_derivatives", {})
        liq_data = deriv.get("coinglass_liquidations", {}).get("data", {})

        total_liq = liq_data.get("total_liquidations_24h_usd")
        if total_liq is not None and total_liq >= self.liq_spike_usd:
            alerts.append(Alert(
                AlertLevel.CRITICAL, "derivatives",
                f"Liquidation spike: ${total_liq / 1e6:.0f}M in 24h (threshold: ${self.liq_spike_usd / 1e6:.0f}M)",
                {"total_liquidations_usd": total_liq},
            ))

        return alerts

    def _check_etf_flows(self, report: dict) -> list[Alert]:
        alerts = []
        etf_raw = report.get("_raw_etf", {})
        etf_data = etf_raw.get("farside_etf", {}).get("data", {})

        total_flow = etf_data.get("total_net_flow_usd")
        if total_flow is None:
            return alerts

        if total_flow >= self.etf_large_inflow:
            alerts.append(Alert(
                AlertLevel.WARNING, "etf",
                f"Large ETF inflow: ${total_flow / 1e6:.0f}M (threshold: ${self.etf_large_inflow / 1e6:.0f}M)",
                {"total_net_flow_usd": total_flow},
            ))
        elif total_flow <= self.etf_large_outflow:
            alerts.append(Alert(
                AlertLevel.CRITICAL, "etf",
                f"Large ETF outflow: ${total_flow / 1e6:.0f}M (threshold: ${self.etf_large_outflow / 1e6:.0f}M)",
                {"total_net_flow_usd": total_flow},
            ))

        return alerts

    def get_history(self, limit: int = 50) -> list[dict]:
        """Return recent alert history."""
        return [a.to_dict() for a in self._history[-limit:]]

    def save_history(self, output_dir: str | Path | None = None) -> Path:
        """Save alert history to a JSON file."""
        if output_dir is None:
            output_dir = get_project_root() / "data" / "alerts"
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        now = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        filepath = output_dir / f"alerts-{now}.json"

        with open(filepath, "w") as f:
            json.dump(self.get_history(), f, indent=2)

        logger.info(f"Alert history saved: {filepath}")
        return filepath
