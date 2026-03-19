"""Bitcoin Intel Agent — Entry point."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone

from loguru import logger

from .scrapers import FearGreedScraper, CoinGeckoScraper
from .utils import load_config, setup_logging


async def run_once() -> list[dict]:
    """Run all active scrapers once and return collected data."""
    config = load_config()
    setup_logging(config)

    logger.info("=== Bitcoin Intel Agent — Starting scrape run ===")

    scrapers = [
        FearGreedScraper(),
        CoinGeckoScraper(),
    ]

    results = []
    for scraper in scrapers:
        try:
            result = await scraper.scrape()
            if result:
                results.append(result)
        finally:
            await scraper.close()

    logger.info(f"Scrape run complete: {len(results)}/{len(scrapers)} sources OK")
    return results


async def main() -> None:
    """Main entry point — run scrapers and print results."""
    results = await run_once()
    for r in results:
        print(json.dumps(r, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
