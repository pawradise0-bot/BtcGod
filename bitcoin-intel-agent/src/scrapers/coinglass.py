"""CoinGlass scraper — Liquidations, Open Interest, Funding Rate via web scraping."""

from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup
from loguru import logger

from .web_scraper import WebScraper


def _parse_money(text: str) -> float | None:
    """Parse money strings like '$245.3M', '$1.2B', '$32,000' into float USD."""
    if not text:
        return None
    text = text.strip().replace(",", "").replace("$", "").replace("+", "")
    multipliers = {"B": 1e9, "M": 1e6, "K": 1e3, "T": 1e12}
    for suffix, mult in multipliers.items():
        if text.upper().endswith(suffix):
            try:
                return float(text[:-1]) * mult
            except ValueError:
                return None
    try:
        return float(text)
    except ValueError:
        return None


def _parse_percentage(text: str) -> float | None:
    """Parse percentage strings like '0.0045%', '-1.2%' into float."""
    if not text:
        return None
    text = text.strip().replace("%", "").replace("+", "")
    try:
        return float(text)
    except ValueError:
        return None


class CoinGlassLiquidationScraper(WebScraper):
    """Scrape 24h liquidation data from CoinGlass."""

    name = "CoinGlass Liquidations"
    source_id = "coinglass_liquidations"
    category = "derivatives"

    URL = "https://www.coinglass.com/liquidations"

    async def _fetch(self) -> dict[str, Any]:
        html = await self._get_page_content(self.URL)
        return self._parse_liquidations(html)

    def _parse_liquidations(self, html: str) -> dict[str, Any]:
        """Extract liquidation data from rendered HTML."""
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(" ", strip=True)

        data: dict[str, Any] = {
            "total_liquidations_24h_usd": None,
            "long_liquidations_24h_usd": None,
            "short_liquidations_24h_usd": None,
        }

        # Strategy: find money values near liquidation-related keywords
        # CoinGlass layout varies, so we use multiple extraction strategies

        # Look for patterns in the page text
        money_pattern = re.compile(r'\$[\d,.]+[BMKT]?')
        all_money = money_pattern.findall(text)

        # Try to find specific elements by common CoinGlass class patterns
        for el in soup.select("[class*='liquidation'], [class*='liq'], [class*='total']"):
            el_text = el.get_text(strip=True)
            parsed = _parse_money(el_text)
            if parsed and parsed > 1_000_000:  # Only consider values > $1M
                if data["total_liquidations_24h_usd"] is None:
                    data["total_liquidations_24h_usd"] = parsed

        # Extract long/short from elements with color indicators or labels
        for el in soup.select("[class*='long'], [class*='green'], [class*='buy']"):
            el_text = el.get_text(strip=True)
            parsed = _parse_money(el_text)
            if parsed and parsed > 1_000_000:
                data["long_liquidations_24h_usd"] = parsed
                break

        for el in soup.select("[class*='short'], [class*='red'], [class*='sell']"):
            el_text = el.get_text(strip=True)
            parsed = _parse_money(el_text)
            if parsed and parsed > 1_000_000:
                data["short_liquidations_24h_usd"] = parsed
                break

        # Fallback: parse money values from page in order
        if data["total_liquidations_24h_usd"] is None and len(all_money) >= 1:
            for m in all_money:
                parsed = _parse_money(m)
                if parsed and parsed > 10_000_000:  # Liquidations typically > $10M
                    data["total_liquidations_24h_usd"] = parsed
                    break

        logger.debug(f"[CoinGlass Liquidations] Extracted: {data}")
        return data

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        # At minimum we need the total, but allow partial data
        if all(v is None for v in data.values()):
            raise ValueError("Could not extract any liquidation data from CoinGlass")
        return data

    def _build_normalized(self, data, scrape_method, duration_ms):
        result = super()._build_normalized(data, scrape_method, duration_ms)
        # Lower confidence for web scraping as selectors may break
        result["metadata"]["confidence"] = 0.7
        return result


class CoinGlassOIScraper(WebScraper):
    """Scrape Open Interest data from CoinGlass."""

    name = "CoinGlass Open Interest"
    source_id = "coinglass_oi"
    category = "derivatives"

    URL = "https://www.coinglass.com/BitcoinOpenInterest"

    async def _fetch(self) -> dict[str, Any]:
        html = await self._get_page_content(self.URL)
        return self._parse_oi(html)

    def _parse_oi(self, html: str) -> dict[str, Any]:
        """Extract Open Interest data from rendered HTML."""
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(" ", strip=True)

        data: dict[str, Any] = {
            "open_interest_total_usd": None,
            "open_interest_change_24h_pct": None,
        }

        # Look for OI total (typically in billions for BTC)
        money_pattern = re.compile(r'\$[\d,.]+[BMKT]?')
        for el in soup.select("[class*='total'], [class*='oi'], [class*='interest']"):
            el_text = el.get_text(strip=True)
            parsed = _parse_money(el_text)
            if parsed and parsed > 1_000_000_000:  # OI typically > $1B
                data["open_interest_total_usd"] = parsed
                break

        # Fallback from all text
        if data["open_interest_total_usd"] is None:
            all_money = money_pattern.findall(text)
            for m in all_money:
                parsed = _parse_money(m)
                if parsed and parsed > 1_000_000_000:
                    data["open_interest_total_usd"] = parsed
                    break

        # Look for 24h change percentage
        pct_pattern = re.compile(r'[+-]?\d+\.?\d*%')
        pct_matches = pct_pattern.findall(text)
        if pct_matches:
            data["open_interest_change_24h_pct"] = _parse_percentage(pct_matches[0])

        logger.debug(f"[CoinGlass OI] Extracted: {data}")
        return data

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if all(v is None for v in data.values()):
            raise ValueError("Could not extract any OI data from CoinGlass")
        return data

    def _build_normalized(self, data, scrape_method, duration_ms):
        result = super()._build_normalized(data, scrape_method, duration_ms)
        result["metadata"]["confidence"] = 0.7
        return result


class CoinGlassFundingScraper(WebScraper):
    """Scrape Funding Rate data from CoinGlass."""

    name = "CoinGlass Funding Rate"
    source_id = "coinglass_funding"
    category = "derivatives"

    URL = "https://www.coinglass.com/FundingRate"

    async def _fetch(self) -> dict[str, Any]:
        html = await self._get_page_content(self.URL)
        return self._parse_funding(html)

    def _parse_funding(self, html: str) -> dict[str, Any]:
        """Extract funding rate data from rendered HTML."""
        soup = BeautifulSoup(html, "lxml")
        text = soup.get_text(" ", strip=True)

        data: dict[str, Any] = {
            "funding_rate_avg": None,
            "funding_rate_binance": None,
            "long_short_ratio": None,
        }

        # Funding rates are small percentages like 0.01%, 0.005%
        pct_pattern = re.compile(r'[+-]?0\.\d{2,6}%')
        pct_matches = pct_pattern.findall(text)

        if pct_matches:
            rates = [_parse_percentage(p) for p in pct_matches if _parse_percentage(p) is not None]
            if rates:
                data["funding_rate_avg"] = sum(rates) / len(rates)
                # Try to identify Binance rate (usually first or labeled)
                data["funding_rate_binance"] = rates[0] if rates else None

        # Look for long/short ratio (typically like 1.15 or 0.85)
        ratio_pattern = re.compile(r'(?:long.?short|l/s|ratio)[:\s]*(\d+\.?\d*)', re.IGNORECASE)
        ratio_match = ratio_pattern.search(text)
        if ratio_match:
            data["long_short_ratio"] = float(ratio_match.group(1))

        logger.debug(f"[CoinGlass Funding] Extracted: {data}")
        return data

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if all(v is None for v in data.values()):
            raise ValueError("Could not extract any funding data from CoinGlass")
        return data

    def _build_normalized(self, data, scrape_method, duration_ms):
        result = super()._build_normalized(data, scrape_method, duration_ms)
        result["metadata"]["confidence"] = 0.7
        return result
