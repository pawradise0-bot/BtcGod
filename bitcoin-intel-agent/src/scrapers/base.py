"""Base scraper class with retry logic and error handling."""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from typing import Any

import httpx
from loguru import logger


class BaseScraper(ABC):
    """Abstract base scraper with retry, timeout, and logging."""

    name: str = "base"
    source_id: str = "base"
    category: str = "unknown"
    max_retries: int = 3
    retry_delay_base: float = 2.0
    timeout: float = 30.0

    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client
        self._owns_client = client is None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self.timeout,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/131.0.0.0 Safari/537.36"
                    )
                },
                follow_redirects=True,
            )
        return self._client

    async def close(self) -> None:
        if self._owns_client and self._client is not None:
            await self._client.aclose()
            self._client = None

    @abstractmethod
    async def _fetch(self) -> dict[str, Any]:
        """Fetch raw data from the source. Must be implemented by subclasses."""

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        """Validate fetched data. Override for custom validation."""
        if not data:
            raise ValueError(f"Empty data from {self.name}")
        return data

    def _fallback_data(self) -> dict[str, Any]:
        """Return fallback data when scraping fails. Override as needed."""
        return {
            "error": True,
            "source_id": self.source_id,
            "message": f"Scraping failed for {self.name}",
        }

    def _build_normalized(self, data: dict[str, Any], scrape_method: str, duration_ms: int) -> dict[str, Any]:
        """Wrap data in the normalized schema envelope."""
        from datetime import datetime, timezone

        return {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_id": self.source_id,
            "category": self.category,
            "data": data,
            "metadata": {
                "scrape_duration_ms": duration_ms,
                "scrape_method": scrape_method,
                "data_freshness": "real-time",
                "confidence": 1.0,
            },
        }

    async def scrape(self) -> dict[str, Any] | None:
        """Execute scraping with retry logic. Returns normalized data or None."""
        for attempt in range(self.max_retries):
            start = time.monotonic()
            try:
                raw = await self._fetch()
                validated = self._validate(raw)
                duration_ms = int((time.monotonic() - start) * 1000)
                result = self._build_normalized(validated, self._scrape_method(), duration_ms)
                logger.info(f"[{self.name}] Scrape OK in {duration_ms}ms")
                return result
            except httpx.HTTPStatusError as e:
                if e.response.status_code in (429, 500, 502, 503, 504):
                    delay = self.retry_delay_base * (2 ** attempt)
                    logger.warning(
                        f"[{self.name}] HTTP {e.response.status_code}, retry {attempt + 1}/{self.max_retries}, "
                        f"waiting {delay}s"
                    )
                    await asyncio.sleep(delay)
                else:
                    logger.error(f"[{self.name}] HTTP {e.response.status_code}: {e}")
                    return self._fallback_data()
            except (httpx.TimeoutException, httpx.ConnectError, ConnectionError) as e:
                delay = self.retry_delay_base * (2 ** attempt)
                logger.warning(
                    f"[{self.name}] Retry {attempt + 1}/{self.max_retries} — {e.__class__.__name__}: {e}, "
                    f"waiting {delay}s"
                )
                await asyncio.sleep(delay)
            except ValueError as e:
                logger.error(f"[{self.name}] Validation error: {e}")
                return self._fallback_data()
            except Exception as e:
                logger.error(f"[{self.name}] Unexpected error: {e}")
                return self._fallback_data()

        logger.error(f"[{self.name}] Failed after {self.max_retries} attempts")
        return None

    def _scrape_method(self) -> str:
        return "api"
