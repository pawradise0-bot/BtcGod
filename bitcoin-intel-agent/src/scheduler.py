"""Scheduler — runs scrape cycles at configurable intervals."""

from __future__ import annotations

import asyncio
import signal
from datetime import datetime, timezone
from typing import Any

from loguru import logger

from .main import run_once
from .utils import load_config


class Scheduler:
    """Interval-based scheduler for the Bitcoin Intel Agent.

    Reads intervals from config.yaml and runs scrape cycles accordingly.
    Supports graceful shutdown via SIGINT/SIGTERM.
    """

    def __init__(self, config: dict | None = None):
        self.config = config or load_config()
        self._running = False
        self._tasks: list[asyncio.Task] = []

        sched = self.config.get("scheduling", {})
        intervals = sched.get("intervals", {})
        self.interval_critical = intervals.get("critical", 30) * 60  # seconds
        self.interval_high = intervals.get("high", 120) * 60

    async def start(self) -> None:
        """Start the scheduler loops."""
        self._running = True

        # Register signal handlers for graceful shutdown
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(sig, self._handle_signal)

        logger.info(
            f"Scheduler starting — critical: {self.interval_critical // 60}m, "
            f"high: {self.interval_high // 60}m"
        )

        # Run an immediate cycle, then start interval loops
        await self._run_critical_cycle()

        self._tasks = [
            asyncio.create_task(self._loop_critical(), name="loop_critical"),
            asyncio.create_task(self._loop_high(), name="loop_high"),
        ]

        try:
            await asyncio.gather(*self._tasks)
        except asyncio.CancelledError:
            logger.info("Scheduler tasks cancelled")

    def _handle_signal(self) -> None:
        """Handle shutdown signal."""
        logger.info("Shutdown signal received, stopping scheduler...")
        self.stop()

    def stop(self) -> None:
        """Stop all scheduler loops."""
        self._running = False
        for task in self._tasks:
            task.cancel()

    async def _loop_critical(self) -> None:
        """Loop for critical-interval sources (price, F&G, liquidations)."""
        while self._running:
            await asyncio.sleep(self.interval_critical)
            if not self._running:
                break
            await self._run_critical_cycle()

    async def _loop_high(self) -> None:
        """Loop for high-interval sources (ETF, on-chain).

        These run at a longer interval but share the same pipeline.
        The include_web flag controls whether Playwright scrapers are used.
        """
        while self._running:
            await asyncio.sleep(self.interval_high)
            if not self._running:
                break
            await self._run_high_cycle()

    async def _run_critical_cycle(self) -> None:
        """Execute a critical-priority scrape cycle (API-only, fast)."""
        logger.info("--- Critical cycle starting ---")
        try:
            report = await run_once(include_web=False)
            alerts = report.get("alerts", [])
            if alerts:
                logger.warning(f"Cycle produced {len(alerts)} alert(s)")
                for alert in alerts:
                    logger.warning(f"  [{alert['level']}] {alert['message']}")
        except Exception as e:
            logger.error(f"Critical cycle failed: {e}")

    async def _run_high_cycle(self) -> None:
        """Execute a full scrape cycle including web scrapers."""
        logger.info("--- Full cycle (with web scrapers) starting ---")
        try:
            report = await run_once(include_web=True)
            alerts = report.get("alerts", [])
            if alerts:
                logger.warning(f"Full cycle produced {len(alerts)} alert(s)")
        except Exception as e:
            logger.error(f"Full cycle failed: {e}")


async def run_scheduler() -> None:
    """Entry point for running the scheduler."""
    scheduler = Scheduler()
    await scheduler.start()
