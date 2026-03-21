"""Tests for Farside ETF Flows scraper."""

from __future__ import annotations

import pytest
import httpx
import respx

from src.scrapers.etf_flows import FarsideETFScraper, _parse_flow_value


# ── Utility function tests ────────────────────────────────────────────

class TestParseFlowValue:
    def test_positive(self):
        assert _parse_flow_value("95.0") == 95.0

    def test_negative_parens(self):
        assert _parse_flow_value("(12.0)") == -12.0

    def test_with_commas(self):
        assert _parse_flow_value("1,234.5") == 1234.5

    def test_dash(self):
        assert _parse_flow_value("-") is None

    def test_empty(self):
        assert _parse_flow_value("") is None

    def test_em_dash(self):
        assert _parse_flow_value("—") is None

    def test_zero(self):
        assert _parse_flow_value("0") == 0.0

    def test_with_dollar(self):
        assert _parse_flow_value("$95.0") == 95.0


# ── Mock HTML ─────────────────────────────────────────────────────────

MOCK_FARSIDE_HTML = """
<html><body>
<table>
    <tr>
        <th>Date</th>
        <th>IBIT</th>
        <th>FBTC</th>
        <th>BITB</th>
        <th>ARKB</th>
        <th>GBTC</th>
        <th>Total</th>
    </tr>
    <tr>
        <td>17 Mar 2026</td>
        <td>80.0</td>
        <td>42.0</td>
        <td>10.5</td>
        <td>25.0</td>
        <td>(12.0)</td>
        <td>145.5</td>
    </tr>
    <tr>
        <td>18 Mar 2026</td>
        <td>95.0</td>
        <td>42.0</td>
        <td>8.5</td>
        <td>25.0</td>
        <td>(12.0)</td>
        <td>158.5</td>
    </tr>
</table>
</body></html>
"""

MOCK_FARSIDE_NO_TABLE_HTML = "<html><body><p>Coming soon</p></body></html>"


# ── Scraper Tests ─────────────────────────────────────────────────────

@pytest.mark.asyncio
@respx.mock
async def test_farside_scrape_success():
    """Test successful ETF flow parsing."""
    respx.get("https://farside.co.uk/btc/").mock(
        return_value=httpx.Response(200, text=MOCK_FARSIDE_HTML)
    )

    scraper = FarsideETFScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["source_id"] == "farside_etf"
    assert result["category"] == "etf"
    assert result["metadata"]["scrape_method"] == "web_static"
    assert result["metadata"]["data_freshness"] == "daily"

    data = result["data"]
    # Should get the last row (18 Mar 2026)
    assert data["date"] == "18 Mar 2026"
    assert data["flows_by_etf"]["IBIT"] == 95_000_000
    assert data["flows_by_etf"]["FBTC"] == 42_000_000
    assert data["flows_by_etf"]["GBTC"] == -12_000_000
    assert data["flows_by_etf"]["ARKB"] == 25_000_000
    assert data["total_net_flow_usd"] == 158_500_000


@pytest.mark.asyncio
@respx.mock
async def test_farside_no_table():
    """Test scraper handles page with no table."""
    respx.get("https://farside.co.uk/btc/").mock(
        return_value=httpx.Response(200, text=MOCK_FARSIDE_NO_TABLE_HTML)
    )

    scraper = FarsideETFScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result.get("error") is True


@pytest.mark.asyncio
@respx.mock
async def test_farside_negative_gbtc():
    """Test that parenthesized values are parsed as negative (outflows)."""
    respx.get("https://farside.co.uk/btc/").mock(
        return_value=httpx.Response(200, text=MOCK_FARSIDE_HTML)
    )

    scraper = FarsideETFScraper()
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["data"]["flows_by_etf"]["GBTC"] < 0


@pytest.mark.asyncio
@respx.mock
async def test_farside_timeout():
    """Test retry on timeout."""
    route = respx.get("https://farside.co.uk/btc/")
    route.side_effect = [
        httpx.ConnectTimeout("timeout"),
        httpx.Response(200, text=MOCK_FARSIDE_HTML),
    ]

    scraper = FarsideETFScraper()
    scraper.retry_delay_base = 0.01
    try:
        result = await scraper.scrape()
    finally:
        await scraper.close()

    assert result is not None
    assert result["data"]["flows_by_etf"]["IBIT"] == 95_000_000
