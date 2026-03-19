"""Base web scraper using Playwright for JS-rendered pages."""

from __future__ import annotations

import asyncio
from typing import Any

from loguru import logger

from .base import BaseScraper


class WebScraper(BaseScraper):
    """Base class for scrapers that need a headless browser (Playwright)."""

    timeout: float = 60.0
    page_wait_ms: int = 5000  # Wait for JS to render

    def __init__(self):
        super().__init__(client=None)
        self._browser = None
        self._playwright = None

    async def _get_browser(self):
        """Lazy-init Playwright browser."""
        if self._browser is None:
            from playwright.async_api import async_playwright

            self._playwright = await async_playwright().start()
            self._browser = await self._playwright.chromium.launch(
                headless=True,
                args=["--no-sandbox", "--disable-dev-shm-usage"],
            )
        return self._browser

    async def _get_page_content(self, url: str, wait_selector: str | None = None) -> str:
        """Navigate to URL and return rendered HTML."""
        browser = await self._get_browser()
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/131.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1920, "height": 1080},
        )
        page = await context.new_page()
        try:
            await page.goto(url, wait_until="networkidle", timeout=self.timeout * 1000)
            if wait_selector:
                await page.wait_for_selector(wait_selector, timeout=self.page_wait_ms)
            else:
                await page.wait_for_timeout(self.page_wait_ms)
            html = await page.content()
            return html
        finally:
            await page.close()
            await context.close()

    async def close(self) -> None:
        """Close browser and Playwright."""
        if self._browser:
            await self._browser.close()
            self._browser = None
        if self._playwright:
            await self._playwright.stop()
            self._playwright = None

    def _scrape_method(self) -> str:
        return "web_js"
