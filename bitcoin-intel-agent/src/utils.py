"""Shared utilities for Bitcoin Intel Agent."""

from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from loguru import logger


def get_project_root() -> Path:
    """Return the project root directory (bitcoin-intel-agent/)."""
    return Path(__file__).resolve().parent.parent


def load_config() -> dict:
    """Load config.yaml and merge with environment variables."""
    root = get_project_root()
    env_path = root / "config" / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        load_dotenv()  # Try default .env locations

    config_path = root / "config" / "config.yaml"
    with open(config_path) as f:
        config = yaml.safe_load(f)

    return config


def load_sources() -> list[dict]:
    """Load sources.yaml and return the list of source definitions."""
    root = get_project_root()
    sources_path = root / "config" / "sources.yaml"
    with open(sources_path) as f:
        data = yaml.safe_load(f)
    return data.get("sources", [])


def setup_logging(config: dict | None = None) -> None:
    """Configure loguru logging based on config."""
    if config is None:
        config = load_config()

    log_cfg = config.get("logging", {})
    level = log_cfg.get("level", "INFO")
    rotation = log_cfg.get("rotation", "10 MB")
    retention = log_cfg.get("retention", "7 days")
    log_path = log_cfg.get("path", "logs/agent.log")

    root = get_project_root()
    full_log_path = root / log_path
    full_log_path.parent.mkdir(parents=True, exist_ok=True)

    logger.add(
        str(full_log_path),
        level=level,
        rotation=rotation,
        retention=retention,
        format="{time:YYYY-MM-DD HH:mm:ss} | {level:<8} | {name}:{function}:{line} | {message}",
    )


def get_env_key(env_var: str) -> str | None:
    """Get an API key from environment variables."""
    return os.environ.get(env_var)
