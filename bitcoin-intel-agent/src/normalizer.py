"""Data normalizer — validates and enriches scraped data into the canonical schema."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from loguru import logger
from pydantic import BaseModel, Field, field_validator


# ── Pydantic models for each data category ────────────────────────────

class ScrapeMeta(BaseModel):
    scrape_duration_ms: int = 0
    scrape_method: str = "api"
    data_freshness: str = "real-time"
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class PriceData(BaseModel):
    price_usd: float
    volume_24h_usd: float | None = None
    change_24h_pct: float | None = None
    market_cap_usd: float | None = None


class SentimentData(BaseModel):
    fear_greed_value: int = Field(ge=0, le=100)
    fear_greed_class: str
    timestamp_unix: int | None = None
    fear_greed_15m: int | None = None
    fear_greed_1h: int | None = None
    fear_greed_4h: int | None = None
    fear_greed_daily: int | None = None


class DerivativesData(BaseModel):
    total_liquidations_24h_usd: float | None = None
    long_liquidations_24h_usd: float | None = None
    short_liquidations_24h_usd: float | None = None
    open_interest_total_usd: float | None = None
    open_interest_change_24h_pct: float | None = None
    funding_rate_avg: float | None = None
    funding_rate_binance: float | None = None
    long_short_ratio: float | None = None


class ETFFlowData(BaseModel):
    total_net_flow_usd: float | None = None
    flows_by_etf: dict[str, float] = Field(default_factory=dict)
    total_aum_usd: float | None = None
    date: str | None = None


class OnChainData(BaseModel):
    exchange_inflow_btc: float | None = None
    exchange_outflow_btc: float | None = None
    exchange_netflow_btc: float | None = None
    exchange_reserves_btc: float | None = None
    miner_position_index: float | None = None
    sopr: float | None = None
    mvrv_zscore: float | None = None
    whale_transactions: list[dict[str, Any]] = Field(default_factory=list)


class NormalizedRecord(BaseModel):
    """Top-level normalized record matching the spec schema."""
    timestamp: str
    source_id: str
    category: str
    data: dict[str, Any]
    metadata: ScrapeMeta

    @field_validator("category")
    @classmethod
    def validate_category(cls, v: str) -> str:
        valid = {"price", "sentiment", "derivatives", "etf", "onchain"}
        if v not in valid:
            raise ValueError(f"Invalid category '{v}', must be one of {valid}")
        return v


# ── Category to model mapping ─────────────────────────────────────────

CATEGORY_MODELS: dict[str, type[BaseModel]] = {
    "price": PriceData,
    "sentiment": SentimentData,
    "derivatives": DerivativesData,
    "etf": ETFFlowData,
    "onchain": OnChainData,
}


def normalize(raw_record: dict[str, Any]) -> NormalizedRecord | None:
    """Validate and normalize a raw scraper result into a NormalizedRecord.

    Returns None if the record contains an error flag or fails validation.
    """
    if raw_record.get("error"):
        logger.warning(f"Skipping error record from {raw_record.get('source_id', '?')}")
        return None

    category = raw_record.get("category", "")
    model_cls = CATEGORY_MODELS.get(category)

    if model_cls is None:
        logger.error(f"Unknown category '{category}' from {raw_record.get('source_id')}")
        return None

    try:
        # Validate the data payload against the category model
        validated_data = model_cls(**raw_record.get("data", {}))

        record = NormalizedRecord(
            timestamp=raw_record.get("timestamp", datetime.now(timezone.utc).isoformat()),
            source_id=raw_record.get("source_id", "unknown"),
            category=category,
            data=validated_data.model_dump(exclude_none=True),
            metadata=ScrapeMeta(**raw_record.get("metadata", {})),
        )
        return record
    except Exception as e:
        logger.error(f"Normalization failed for {raw_record.get('source_id')}: {e}")
        return None


def normalize_batch(raw_records: list[dict[str, Any]]) -> list[NormalizedRecord]:
    """Normalize a batch of raw records, skipping failures."""
    results = []
    for raw in raw_records:
        record = normalize(raw)
        if record:
            results.append(record)
    logger.info(f"Normalized {len(results)}/{len(raw_records)} records")
    return results
