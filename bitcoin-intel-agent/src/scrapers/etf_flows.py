"""ETF Flows scraper — Farside Investors (static HTML table)."""

from __future__ import annotations

import re
from typing import Any

import httpx
from bs4 import BeautifulSoup
from loguru import logger

from .base import BaseScraper


# Known spot Bitcoin ETF tickers — sorted longest first to avoid partial matches (e.g. BTC matching GBTC)
ETF_TICKERS = ["GBTC", "IBIT", "FBTC", "BITB", "ARKB", "BTCO", "EZBC", "BRRR", "HODL", "BTCW", "BTC"]


def _parse_flow_value(text: str) -> float | None:
    """Parse ETF flow values from Farside table cells.

    Values are in millions, e.g. '95.0' means $95M, '(12.0)' means -$12M outflow.
    """
    if not text:
        return None
    text = text.strip().replace(",", "").replace("$", "").replace("\xa0", "")

    # Empty or dash means no data
    if text in ("-", "", "—", "–"):
        return None

    # Parentheses indicate negative (outflow)
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]

    try:
        value = float(text)
        return -value if negative else value
    except ValueError:
        return None


class FarsideETFScraper(BaseScraper):
    """Scrape daily Bitcoin ETF flows from Farside Investors (static HTML)."""

    name = "Farside ETF Flows"
    source_id = "farside_etf"
    category = "etf"
    timeout = 30.0

    URL = "https://farside.co.uk/btc/"

    async def _fetch(self) -> dict[str, Any]:
        client = await self._get_client()
        resp = await client.get(self.URL)
        resp.raise_for_status()
        return self._parse_etf_table(resp.text)

    def _parse_etf_table(self, html: str) -> dict[str, Any]:
        """Parse the Farside ETF flows HTML table."""
        soup = BeautifulSoup(html, "lxml")

        data: dict[str, Any] = {
            "total_net_flow_usd": None,
            "flows_by_etf": {},
            "date": None,
        }

        # Find the main data table
        tables = soup.find_all("table")
        if not tables:
            raise ValueError("No tables found on Farside page")

        # The main table has ETF tickers as column headers
        main_table = None
        header_cells = []

        for table in tables:
            headers = table.find_all("th")
            header_texts = [h.get_text(strip=True) for h in headers]
            # Check if this table has ETF ticker columns
            if any(ticker in header_texts for ticker in ETF_TICKERS):
                main_table = table
                header_cells = header_texts
                break

        if main_table is None:
            # Fallback: use the largest table
            main_table = max(tables, key=lambda t: len(t.find_all("tr")))
            first_row = main_table.find("tr")
            if first_row:
                header_cells = [c.get_text(strip=True) for c in first_row.find_all(["th", "td"])]

        if not header_cells:
            raise ValueError("Could not identify ETF table headers")

        # Find the last data row (most recent date)
        rows = main_table.find_all("tr")
        last_data_row = None

        for row in reversed(rows):
            cells = row.find_all("td")
            if len(cells) >= 3:
                # Check if first cell looks like a date
                first_cell = cells[0].get_text(strip=True)
                if re.search(r'\d', first_cell):
                    last_data_row = cells
                    data["date"] = first_cell
                    break

        if last_data_row is None:
            raise ValueError("Could not find data rows in ETF table")

        # Map columns to tickers and extract values
        total_flow = 0.0
        has_data = False

        for i, cell in enumerate(last_data_row):
            if i >= len(header_cells):
                break
            header = header_cells[i].upper().strip()
            cell_text = cell.get_text(strip=True)

            # Check if header matches a known ETF ticker
            for ticker in ETF_TICKERS:
                if ticker in header:
                    value = _parse_flow_value(cell_text)
                    if value is not None:
                        # Values on Farside are in millions
                        data["flows_by_etf"][ticker] = value * 1_000_000
                        total_flow += value * 1_000_000
                        has_data = True
                    break

            # Check for "Total" column
            if "TOTAL" in header or "NET" in header:
                total_val = _parse_flow_value(cell_text)
                if total_val is not None:
                    data["total_net_flow_usd"] = total_val * 1_000_000
                    has_data = True

        # If no explicit total, sum individual flows
        if data["total_net_flow_usd"] is None and data["flows_by_etf"]:
            data["total_net_flow_usd"] = total_flow

        if not has_data:
            raise ValueError("Could not extract any ETF flow data")

        logger.debug(f"[Farside ETF] Extracted: date={data['date']}, total={data['total_net_flow_usd']}")
        return data

    def _validate(self, data: dict[str, Any]) -> dict[str, Any]:
        if not data.get("flows_by_etf") and data.get("total_net_flow_usd") is None:
            raise ValueError("No ETF flow data extracted")
        return data

    def _build_normalized(self, data, scrape_method, duration_ms):
        result = super()._build_normalized(data, scrape_method, duration_ms)
        result["metadata"]["scrape_method"] = "web_static"
        result["metadata"]["data_freshness"] = "daily"
        result["metadata"]["confidence"] = 0.85
        return result

    def _scrape_method(self) -> str:
        return "web_static"
