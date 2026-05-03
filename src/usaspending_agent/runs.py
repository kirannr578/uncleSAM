"""Run identifiers and manifest IO."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from usaspending_agent.config import normalized_dir, raw_dir
from usaspending_agent.filters import SpendingByAwardFilters, default_spending_fields


def canonical_payload(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str)


def compute_run_id(
    filters: SpendingByAwardFilters,
    *,
    limit: int | None,
    sort: str | None,
    order: str,
) -> str:
    """Deterministic id from filters + pagination semantics."""

    payload = {
        "filters": filters.to_api_dict(),
        "limit": limit,
        "sort": sort,
        "order": order,
    }
    return hashlib.sha256(canonical_payload(payload).encode()).hexdigest()


def manifest_path(run_id: str) -> Path:
    return raw_dir() / run_id / "meta.json"


def normalized_parquet_path(run_id: str) -> Path:
    return normalized_dir() / f"{run_id}.parquet"


def normalized_jsonl_path(run_id: str) -> Path:
    return normalized_dir() / f"{run_id}.jsonl"


def features_json_path(run_id: str) -> Path:
    from usaspending_agent.config import features_dir

    return features_dir() / f"{run_id}.json"


def write_manifest(
    run_id: str,
    *,
    filters: SpendingByAwardFilters,
    fields: list[str],
    limit: int | None,
    sort: str | None,
    order: str,
    enrich: bool,
    extra: dict[str, Any] | None = None,
) -> Path:
    raw_dir().mkdir(parents=True, exist_ok=True)
    path = manifest_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    body: dict[str, Any] = {
        "run_id": run_id,
        "filters": filters.to_api_dict(),
        "fields": fields,
        "limit": limit,
        "sort": sort,
        "order": order,
        "enrich": enrich,
        "default_fields": fields == default_spending_fields(),
    }
    if extra:
        body["extra"] = extra
    path.write_text(json.dumps(body, indent=2), encoding="utf-8")
    return path


def load_manifest(run_id: str) -> dict[str, Any]:
    p = manifest_path(run_id)
    if not p.exists():
        raise FileNotFoundError(f"No manifest for run_id={run_id} at {p}")
    return json.loads(p.read_text(encoding="utf-8"))
