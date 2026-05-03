"""Environment-backed configuration."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def base_url() -> str:
    return os.getenv("USASPENDING_BASE_URL", "https://api.usaspending.gov").rstrip("/")


def max_concurrency() -> int:
    return int(os.getenv("USASPENDING_MAX_CONCURRENCY", "4"))


def page_delay_sec() -> float:
    return float(os.getenv("USASPENDING_PAGE_DELAY_SEC", "0.15"))


def cache_path() -> Path:
    raw = os.getenv("USASPENDING_CACHE_PATH")
    if raw:
        return Path(raw)
    return Path.cwd() / ".cache" / "usaspending_cache.sqlite3"


def data_dir() -> Path:
    return Path.cwd() / "data"


def raw_dir() -> Path:
    return data_dir() / "raw"


def normalized_dir() -> Path:
    return data_dir() / "normalized"


def features_dir() -> Path:
    return data_dir() / "features"
