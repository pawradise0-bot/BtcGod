"""Tests for CoinGlass web scrapers (Liquidations, OI, Funding Rate)."""

from __future__ import annotations

import pytest
from unittest.mock import AsyncMock, patch

from src.scrapers.coinglass import (
    CoinGlassLiquidationScraper,
    CoinGlassOIScraper,
    CoinGlassFundingScraper,
    _parse_money,
    _parse_percentage,
)


# ── Utility function tests ────────────────────────────────────────────

class TestParseMoney:
    def test_millions(self):
        assert _parse_money("$245.3M") == 245_300_000

    def test_billions(self):
        assert _parse_money("$32.1B") == 32_100_000_000

    def test_thousands(self):
        assert _parse_money("$500K") == 500_000

    def test_plain_number(self):
        assert _parse_money("$32,000") == 32_000

    def test_no_dollar_sign(self):
        assert _parse_money("245.3M") == 245_300_000

    def test_empty(self):
        assert _parse_money("") is None

    def test_none(self):
        assert _parse_money(None) is None

    def test_invalid(self):
        assert _parse_money("abc") is None


class TestParsePercentage:
    def test_positive(self):
        assert _parse_percentage("0.0045%") == 0.0045

    def test_negative(self):
        assert _parse_percentage("-1.2%") == -1.2

    def test_with_plus(self):
        assert _parse_percentage("+2.5%") == 2.5

    def test_empty(self):
        assert _parse_percentage("") is None

    def test_none(self):
        assert _parse_percentage(None) is None


# ── Mock HTML for testing ─────────────────────────────────────────────

MOCK_LIQUIDATION_HTML = """
<html><body>
<div class="liquidation-total">$245.3M</div>
<div class="long-liq-value">$180.1M</div>
<div class="short-liq-value">$65.2M</div>
<table>
    <tr><td>BTC</td><td class="total">$245.3M</td></tr>
</table>
</body></html>
"""

MOCK_OI_HTML = """
<html><body>
<div class="oi-total">$32.1B</div>
<span class="change">+2.5%</span>
<table>
    <tr><td>Total OI</td><td>$32.1B</td></tr>
</table>
</body></html>
"""

MOCK_FUNDING_HTML = """
<html><body>
<div class="funding-rates">
    <span>0.0045%</span>
    <span>0.0050%</span>
    <span>0.0038%</span>
</div>
<div>Long/Short Ratio: 1.15</div>
</body></html>
"""

MOCK_EMPTY_HTML = "<html><body><p>No data available</p></body></html>"


# ── Liquidation Scraper Tests ─────────────────────────────────────────

@pytest.mark.asyncio
async def test_liquidation_parse_success():
    """Test liquidation data extraction from HTML."""
    scraper = CoinGlassLiquidationScraper()
    data = scraper._parse_liquidations(MOCK_LIQUIDATION_HTML)

    assert data["total_liquidations_24h_usd"] == 245_300_000
    assert data["long_liquidations_24h_usd"] == 180_100_000
    assert data["short_liquidations_24h_usd"] == 65_200_000


@pytest.mark.asyncio
async def test_liquidation_empty_html():
    """Test liquidation scraper raises on empty page."""
    scraper = CoinGlassLiquidationScraper()
    with pytest.raises(ValueError, match="Could not extract any liquidation data"):
        scraper._validate(scraper._parse_liquidations(MOCK_EMPTY_HTML))


@pytest.mark.asyncio
async def test_liquidation_full_scrape():
    """Test full scrape pipeline with mocked browser."""
    scraper = CoinGlassLiquidationScraper()
    scraper._get_page_content = AsyncMock(return_value=MOCK_LIQUIDATION_HTML)

    result = await scraper.scrape()
    await scraper.close()

    assert result is not None
    assert result["source_id"] == "coinglass_liquidations"
    assert result["category"] == "derivatives"
    assert result["metadata"]["scrape_method"] == "web_js"
    assert result["metadata"]["confidence"] == 0.7
    assert result["data"]["total_liquidations_24h_usd"] == 245_300_000


# ── Open Interest Scraper Tests ───────────────────────────────────────

@pytest.mark.asyncio
async def test_oi_parse_success():
    """Test OI data extraction from HTML."""
    scraper = CoinGlassOIScraper()
    data = scraper._parse_oi(MOCK_OI_HTML)

    assert data["open_interest_total_usd"] == 32_100_000_000
    assert data["open_interest_change_24h_pct"] == 2.5


@pytest.mark.asyncio
async def test_oi_full_scrape():
    """Test full OI scrape pipeline with mocked browser."""
    scraper = CoinGlassOIScraper()
    scraper._get_page_content = AsyncMock(return_value=MOCK_OI_HTML)

    result = await scraper.scrape()
    await scraper.close()

    assert result is not None
    assert result["source_id"] == "coinglass_oi"
    assert result["data"]["open_interest_total_usd"] == 32_100_000_000


# ── Funding Rate Scraper Tests ────────────────────────────────────────

@pytest.mark.asyncio
async def test_funding_parse_success():
    """Test funding rate extraction from HTML."""
    scraper = CoinGlassFundingScraper()
    data = scraper._parse_funding(MOCK_FUNDING_HTML)

    assert data["funding_rate_avg"] is not None
    assert abs(data["funding_rate_avg"] - 0.00443) < 0.001  # avg of 0.0045, 0.005, 0.0038
    assert data["long_short_ratio"] == 1.15


@pytest.mark.asyncio
async def test_funding_full_scrape():
    """Test full funding scrape pipeline with mocked browser."""
    scraper = CoinGlassFundingScraper()
    scraper._get_page_content = AsyncMock(return_value=MOCK_FUNDING_HTML)

    result = await scraper.scrape()
    await scraper.close()

    assert result is not None
    assert result["source_id"] == "coinglass_funding"
    assert result["category"] == "derivatives"


@pytest.mark.asyncio
async def test_funding_empty_html():
    """Test funding scraper handles empty page."""
    scraper = CoinGlassFundingScraper()
    scraper._get_page_content = AsyncMock(return_value=MOCK_EMPTY_HTML)

    result = await scraper.scrape()
    await scraper.close()

    # Should return fallback error data
    assert result is not None
    assert result.get("error") is True
