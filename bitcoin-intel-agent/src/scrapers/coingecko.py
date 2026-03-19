"""CoinGecko BTC price scraper — free API."""

from __future__ import annotations

from typing import Any

from .base import BaseScraper


class CoinGeckoScraper(BaseScraper):
    """Scrape BTC price data from CoinGecko free API."""

    name = "CoinGecko BTC Price"
    source_id = "coingecko_btc"
    category = "price"

    API_URL = "https://api.coingecko.com/api/v3/simple/price"

    async def _fetch(self) -> dict[str, Any]:
        client = await self._get_client()
        params = {
            "ids": "bitcoin",
            "vs_currencies": "usd",
            "include_24hr_vol": "true",
            "include_24hr_change": "true",
            "include_market_cap": "true",
        }
        resp = await client.get(self.API_URL, params=params)
        resp.raise_for_status()
        return resp.json()

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if "bitcoin" not in data:
            raise ValueError("Missing 'bitcoin' key in CoinGecko response")
        btc = data["bitcoin"]
        price = btc.get("usd")
        if price is None or price <= 0:
            raise ValueError(f"Invalid BTC price: {price}")
        return {
            "price_usd": price,
            "volume_24h_usd": btc.get("usd_24h_vol"),
            "change_24h_pct": btc.get("usd_24h_change"),
            "market_cap_usd": btc.get("usd_market_cap"),
        }
