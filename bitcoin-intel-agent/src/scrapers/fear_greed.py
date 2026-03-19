"""Fear & Greed Index scraper — Alternative.me free API."""

from __future__ import annotations

from typing import Any

from .base import BaseScraper


class FearGreedScraper(BaseScraper):
    """Scrape the Crypto Fear & Greed Index from Alternative.me."""

    name = "Alternative.me Fear & Greed"
    source_id = "fear_greed_alt"
    category = "sentiment"

    API_URL = "https://api.alternative.me/fng/"

    async def _fetch(self) -> dict[str, Any]:
        client = await self._get_client()
        resp = await client.get(self.API_URL, params={"limit": 1})
        resp.raise_for_status()
        raw = resp.json()
        return raw

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if "data" not in data or len(data["data"]) == 0:
            raise ValueError("Missing 'data' field in Fear & Greed response")
        entry = data["data"][0]
        value = int(entry["value"])
        if not 0 <= value <= 100:
            raise ValueError(f"Fear & Greed value out of range: {value}")
        return {
            "fear_greed_value": value,
            "fear_greed_class": entry["value_classification"],
            "timestamp_unix": int(entry["timestamp"]),
        }
