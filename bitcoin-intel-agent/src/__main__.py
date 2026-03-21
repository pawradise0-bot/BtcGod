"""CLI entry point: python -m src [command]"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys

from .main import main, run_once
from .scheduler import run_scheduler


def cli() -> None:
    parser = argparse.ArgumentParser(
        prog="bitcoin-intel-agent",
        description="Bitcoin Intel Agent — Market intelligence pipeline",
    )
    sub = parser.add_subparsers(dest="command", help="Available commands")

    # run: single scrape cycle
    run_parser = sub.add_parser("run", help="Run a single scrape cycle")
    run_parser.add_argument(
        "--web", action="store_true",
        help="Include Playwright-based web scrapers (CoinGlass)",
    )
    run_parser.add_argument(
        "--markdown", action="store_true",
        help="Output report as Markdown instead of JSON",
    )

    # schedule: continuous operation
    sub.add_parser("schedule", help="Start the scheduler (continuous mode)")

    args = parser.parse_args()

    if args.command == "run":
        report = asyncio.run(run_once(include_web=args.web))
        if args.markdown:
            from .reporter import ReportGenerator
            print(ReportGenerator(None).report_to_markdown(report))  # type: ignore
        else:
            print(json.dumps(report, indent=2))

    elif args.command == "schedule":
        asyncio.run(run_scheduler())

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    cli()
