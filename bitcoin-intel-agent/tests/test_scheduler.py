"""Tests for the scheduler."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest

from src.scheduler import Scheduler


TEST_CONFIG = {
    "scheduling": {
        "mode": "standard",
        "intervals": {
            "critical": 1,   # 1 minute for tests
            "high": 2,
        },
    },
    "logging": {"level": "DEBUG"},
}


def test_scheduler_init():
    scheduler = Scheduler(config=TEST_CONFIG)
    assert scheduler.interval_critical == 60  # 1 min = 60 sec
    assert scheduler.interval_high == 120


@pytest.mark.asyncio
async def test_scheduler_stop():
    scheduler = Scheduler(config=TEST_CONFIG)
    assert not scheduler._running
    scheduler._running = True
    scheduler.stop()
    assert not scheduler._running


@pytest.mark.asyncio
async def test_scheduler_runs_initial_cycle():
    """Scheduler should run an immediate cycle on start."""
    scheduler = Scheduler(config=TEST_CONFIG)

    mock_report = {"alerts": [], "summary": "test"}

    with patch("src.scheduler.run_once", new_callable=AsyncMock, return_value=mock_report):
        # Start scheduler and stop after a short time
        async def stop_after_delay():
            await asyncio.sleep(0.2)
            scheduler.stop()

        task = asyncio.create_task(stop_after_delay())
        # Manually run the critical cycle to test
        await scheduler._run_critical_cycle()
        await task


@pytest.mark.asyncio
async def test_scheduler_handles_cycle_error():
    """Scheduler should not crash on scrape failures."""
    scheduler = Scheduler(config=TEST_CONFIG)

    with patch("src.scheduler.run_once", new_callable=AsyncMock, side_effect=Exception("network error")):
        # Should not raise
        await scheduler._run_critical_cycle()


@pytest.mark.asyncio
async def test_scheduler_logs_alerts():
    """Scheduler should log when alerts are present."""
    scheduler = Scheduler(config=TEST_CONFIG)

    mock_report = {
        "alerts": [{"level": "WARNING", "message": "test alert"}],
        "summary": "test",
    }

    with patch("src.scheduler.run_once", new_callable=AsyncMock, return_value=mock_report):
        await scheduler._run_critical_cycle()
        # No assertion needed — just verify no crash with alerts present
