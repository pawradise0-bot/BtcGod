"""Bitcoin Intel Agent — Entry point."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from loguru import logger

from .normalizer import normalize_batch
from .reporter import ReportGenerator
from .scrapers import (
    CoinGeckoScraper,
    CoinGlassFundingScraper,
    CoinGlassLiquidationScraper,
    CoinGlassOIScraper,
    FarsideETFScraper,
    FearGreedScraper,
)
from .storage import Storage
from .utils import get_project_root, load_config, setup_logging


async def run_once(include_web: bool = False) -> dict:
    """Run all active scrapers, normalize, store, and generate a report.

    Args:
        include_web: If True, include Playwright-based web scrapers (CoinGlass).
                     Set to False for lightweight API-only runs.

    Returns:
        The generated report dictionary.
    """
    config = load_config()
    setup_logging(config)
    root = get_project_root()

    logger.info("=== Bitcoin Intel Agent — Starting scrape run ===")

    # 1. Scrape
    scrapers = [
        FearGreedScraper(),
        CoinGeckoScraper(),
        FarsideETFScraper(),
    ]
    if include_web:
        scrapers.extend([
            CoinGlassLiquidationScraper(),
            CoinGlassOIScraper(),
            CoinGlassFundingScraper(),
        ])

    raw_results = []
    for scraper in scrapers:
        try:
            result = await scraper.scrape()
            if result:
                raw_results.append(result)
        finally:
            await scraper.close()

    logger.info(f"Scrape complete: {len(raw_results)}/{len(scrapers)} sources OK")

    # 2. Normalize
    normalized = normalize_batch(raw_results)

    # 3. Store
    db_path = root / config.get("storage", {}).get("db_path", "data/db/bitcoin_intel.db")
    storage = Storage(db_path)
    await storage.connect()

    if normalized:
        await storage.save_batch(normalized)

    # Cleanup old data
    retention = config.get("storage", {}).get("retention_days", 30)
    await storage.cleanup(retention_days=retention)

    # 4. Generate report
    reporter = ReportGenerator(storage)
    report = await reporter.generate()

    # Save report to file
    report_dir = root / "data" / "reports"
    filepath = await reporter.save_report(report, report_dir)

    await storage.close()

    logger.info(f"Run complete — report: {filepath}")
    return report


async def main() -> None:
    """Main entry point — run full pipeline and print report."""
    report = await run_once()
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
