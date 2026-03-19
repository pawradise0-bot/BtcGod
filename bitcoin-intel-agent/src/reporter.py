"""Report generator — produces structured JSON/Markdown market intelligence reports."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from loguru import logger

from .storage import Storage


def _fmt_money(value: float | None) -> str:
    """Format a USD value: $1.23B, $245M, $1.5K."""
    if value is None:
        return "N/A"
    abs_val = abs(value)
    sign = "+" if value >= 0 else "-"
    if abs_val >= 1e9:
        return f"{sign}${abs_val / 1e9:.1f}B"
    if abs_val >= 1e6:
        return f"{sign}${abs_val / 1e6:.0f}M"
    if abs_val >= 1e3:
        return f"{sign}${abs_val / 1e3:.1f}K"
    return f"{sign}${abs_val:.0f}"


def _fmt_pct(value: float | None) -> str:
    """Format a percentage value."""
    if value is None:
        return "N/A"
    return f"{value:+.2f}%"


class ReportGenerator:
    """Generate market intelligence reports from stored data."""

    def __init__(self, storage: Storage):
        self.storage = storage

    async def generate(self) -> dict[str, Any]:
        """Generate a full market snapshot report from latest data."""
        snapshot = await self.storage.get_latest_snapshot()

        now = datetime.now(timezone.utc)
        report_id = f"BTC-INTEL-{now.strftime('%Y%m%d-%H%M%S')}"

        report: dict[str, Any] = {
            "report_id": report_id,
            "generated_at": now.isoformat(),
            "market_snapshot": self._build_market_snapshot(snapshot),
            "derivatives_overview": self._build_derivatives(snapshot),
            "institutional_flow": self._build_etf(snapshot),
            "onchain_signals": self._build_onchain(snapshot),
            "alerts": [],
            "summary": "",
        }

        report["alerts"] = self._generate_alerts(report)
        report["summary"] = self._generate_summary(report)

        return report

    def _build_market_snapshot(self, snapshot: dict) -> dict[str, Any]:
        """Build price + sentiment snapshot."""
        result: dict[str, Any] = {
            "price_usd": None,
            "change_24h_pct": None,
            "volume_24h_usd": None,
            "fear_greed": None,
            "fear_greed_class": None,
        }

        price_data = snapshot.get("coingecko_btc", {}).get("data", {})
        if price_data:
            result["price_usd"] = price_data.get("price_usd")
            result["change_24h_pct"] = price_data.get("change_24h_pct")
            result["volume_24h_usd"] = price_data.get("volume_24h_usd")

        sentiment_data = snapshot.get("fear_greed_alt", {}).get("data", {})
        if sentiment_data:
            result["fear_greed"] = sentiment_data.get("fear_greed_value")
            result["fear_greed_class"] = sentiment_data.get("fear_greed_class")

        return result

    def _build_derivatives(self, snapshot: dict) -> dict[str, Any]:
        """Build derivatives overview from liquidation/OI/funding data."""
        result: dict[str, Any] = {
            "total_liquidations_24h": "N/A",
            "dominant_liquidation_side": "N/A",
            "open_interest": "N/A",
            "oi_change_24h": "N/A",
            "funding_rate": "N/A",
            "long_short_ratio": None,
        }

        liq_data = snapshot.get("coinglass_liquidations", {}).get("data", {})
        if liq_data:
            result["total_liquidations_24h"] = _fmt_money(
                liq_data.get("total_liquidations_24h_usd")
            )
            long_liq = liq_data.get("long_liquidations_24h_usd", 0) or 0
            short_liq = liq_data.get("short_liquidations_24h_usd", 0) or 0
            if long_liq or short_liq:
                result["dominant_liquidation_side"] = "longs" if long_liq > short_liq else "shorts"

        oi_data = snapshot.get("coinglass_oi", {}).get("data", {})
        if oi_data:
            result["open_interest"] = _fmt_money(oi_data.get("open_interest_total_usd"))
            result["oi_change_24h"] = _fmt_pct(oi_data.get("open_interest_change_24h_pct"))

        funding_data = snapshot.get("coinglass_funding", {}).get("data", {})
        if funding_data:
            rate = funding_data.get("funding_rate_avg")
            result["funding_rate"] = f"{rate:.4f}%" if rate is not None else "N/A"
            result["long_short_ratio"] = funding_data.get("long_short_ratio")

        return result

    def _build_etf(self, snapshot: dict) -> dict[str, Any]:
        """Build ETF flow section."""
        result: dict[str, Any] = {
            "etf_net_flow_today": "N/A",
            "top_inflow": "N/A",
            "top_outflow": "N/A",
            "date": None,
            "flows_by_etf": {},
        }

        etf_data = snapshot.get("farside_etf", {}).get("data", {})
        if etf_data:
            result["etf_net_flow_today"] = _fmt_money(etf_data.get("total_net_flow_usd"))
            result["date"] = etf_data.get("date")

            flows = etf_data.get("flows_by_etf", {})
            result["flows_by_etf"] = {k: _fmt_money(v) for k, v in flows.items()}

            if flows:
                top_in = max(flows, key=flows.get)  # type: ignore
                top_out = min(flows, key=flows.get)  # type: ignore
                result["top_inflow"] = f"{top_in}: {_fmt_money(flows[top_in])}"
                if flows[top_out] < 0:
                    result["top_outflow"] = f"{top_out}: {_fmt_money(flows[top_out])}"

        return result

    def _build_onchain(self, snapshot: dict) -> dict[str, Any]:
        """Build on-chain signals section (placeholder for future sources)."""
        return {
            "exchange_netflow": "N/A",
            "sopr": "N/A",
            "mvrv_zscore": "N/A",
            "note": "On-chain sources require API keys (CryptoQuant, Glassnode)",
        }

    def _generate_alerts(self, report: dict) -> list[dict[str, str]]:
        """Generate alerts based on thresholds from config."""
        alerts = []
        ms = report.get("market_snapshot", {})

        # Fear & Greed extremes
        fg = ms.get("fear_greed")
        if fg is not None:
            if fg <= 20:
                alerts.append({
                    "level": "CRITICAL",
                    "message": f"Extreme Fear detected: Fear & Greed = {fg}",
                })
            elif fg <= 30:
                alerts.append({
                    "level": "WARNING",
                    "message": f"Fear zone: Fear & Greed = {fg}",
                })
            elif fg >= 80:
                alerts.append({
                    "level": "CRITICAL",
                    "message": f"Extreme Greed detected: Fear & Greed = {fg}",
                })
            elif fg >= 70:
                alerts.append({
                    "level": "WARNING",
                    "message": f"Greed zone: Fear & Greed = {fg}",
                })

        # Large price moves
        change = ms.get("change_24h_pct")
        if change is not None:
            if abs(change) >= 5:
                direction = "pump" if change > 0 else "dump"
                alerts.append({
                    "level": "WARNING",
                    "message": f"Significant 24h {direction}: {change:+.1f}%",
                })

        return alerts

    def _generate_summary(self, report: dict) -> str:
        """Generate a human-readable summary of the report."""
        parts = []
        ms = report.get("market_snapshot", {})

        # Price + sentiment
        price = ms.get("price_usd")
        fg = ms.get("fear_greed")
        fg_class = ms.get("fear_greed_class", "")
        change = ms.get("change_24h_pct")

        if price:
            parts.append(f"BTC at ${price:,.0f} ({_fmt_pct(change)} 24h)")
        if fg:
            parts.append(f"Market sentiment: {fg_class} ({fg}/100)")

        # Derivatives
        deriv = report.get("derivatives_overview", {})
        liq = deriv.get("total_liquidations_24h")
        if liq and liq != "N/A":
            side = deriv.get("dominant_liquidation_side", "?")
            parts.append(f"Liquidations 24h: {liq} (mostly {side})")

        oi = deriv.get("open_interest")
        if oi and oi != "N/A":
            parts.append(f"OI: {oi} ({deriv.get('oi_change_24h', 'N/A')} 24h)")

        # ETF
        etf = report.get("institutional_flow", {})
        etf_flow = etf.get("etf_net_flow_today")
        if etf_flow and etf_flow != "N/A":
            parts.append(f"ETF net flow: {etf_flow}")
            top_in = etf.get("top_inflow", "")
            if top_in != "N/A":
                parts.append(f"Led by {top_in}")

        # Alerts count
        n_alerts = len(report.get("alerts", []))
        if n_alerts:
            parts.append(f"{n_alerts} alert(s) triggered")

        return ". ".join(parts) + "." if parts else "No data available."

    async def save_report(self, report: dict, output_dir: str | Path) -> Path:
        """Save report as JSON file. Returns the file path."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        filename = f"{report['report_id']}.json"
        filepath = output_dir / filename

        with open(filepath, "w") as f:
            json.dump(report, f, indent=2)

        logger.info(f"Report saved: {filepath}")
        return filepath

    def report_to_markdown(self, report: dict) -> str:
        """Convert report to readable Markdown format."""
        lines = []
        lines.append(f"# Bitcoin Intel Report")
        lines.append(f"**{report['report_id']}** — {report['generated_at']}")
        lines.append("")

        # Market Snapshot
        ms = report.get("market_snapshot", {})
        lines.append("## Market Snapshot")
        lines.append(f"- **Price**: ${ms.get('price_usd', 'N/A'):,.0f}" if ms.get("price_usd") else "- **Price**: N/A")
        lines.append(f"- **24h Change**: {_fmt_pct(ms.get('change_24h_pct'))}")
        lines.append(f"- **Fear & Greed**: {ms.get('fear_greed', 'N/A')} ({ms.get('fear_greed_class', 'N/A')})")
        lines.append("")

        # Derivatives
        deriv = report.get("derivatives_overview", {})
        lines.append("## Derivatives")
        lines.append(f"- **Liquidations 24h**: {deriv.get('total_liquidations_24h', 'N/A')}")
        lines.append(f"- **Dominant Side**: {deriv.get('dominant_liquidation_side', 'N/A')}")
        lines.append(f"- **Open Interest**: {deriv.get('open_interest', 'N/A')} ({deriv.get('oi_change_24h', 'N/A')})")
        lines.append(f"- **Funding Rate**: {deriv.get('funding_rate', 'N/A')}")
        lines.append("")

        # ETF
        etf = report.get("institutional_flow", {})
        lines.append("## ETF Flows")
        lines.append(f"- **Net Flow**: {etf.get('etf_net_flow_today', 'N/A')}")
        lines.append(f"- **Top Inflow**: {etf.get('top_inflow', 'N/A')}")
        lines.append(f"- **Top Outflow**: {etf.get('top_outflow', 'N/A')}")
        lines.append("")

        # Alerts
        alerts = report.get("alerts", [])
        if alerts:
            lines.append("## Alerts")
            for a in alerts:
                icon = "🔴" if a["level"] == "CRITICAL" else "🟡"
                lines.append(f"- {icon} **{a['level']}**: {a['message']}")
            lines.append("")

        # Summary
        lines.append("## Summary")
        lines.append(report.get("summary", "No data available."))

        return "\n".join(lines)
