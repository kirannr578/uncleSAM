"""Aggregate statistics over normalized awards for estimator features."""

from __future__ import annotations

from collections import Counter
from typing import Any

import pandas as pd

from usaspending_agent.schema import Award


def _quantiles(s: pd.Series) -> dict[str, float | None]:
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return {"p10": None, "p50": None, "p90": None}
    return {
        "p10": float(s.quantile(0.10)),
        "p50": float(s.quantile(0.50)),
        "p90": float(s.quantile(0.90)),
    }


def _mean_or_none(s: pd.Series) -> float | None:
    s = pd.to_numeric(s, errors="coerce").dropna()
    if s.empty:
        return None
    return float(s.mean())


def build_features_from_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Global + per-NAICS aggregates from normalized flat rows."""

    if not rows:
        return {
            "award_count": 0,
            "global": {},
            "by_naics": {},
            "pricing_mix": {},
            "set_aside_mix": {},
            "top_recipients_by_award_amount": [],
        }

    df = pd.DataFrame(rows)

    money_col = "award_amount"
    if money_col not in df.columns:
        money_col = "total_obligation"

    offers = None
    if "number_of_offers_received" in df.columns:
        offers = pd.to_numeric(df["number_of_offers_received"], errors="coerce")

    global_block: dict[str, Any] = {
        "award_count": len(df),
        "award_amount_quantiles": _quantiles(df[money_col]) if money_col in df.columns else {},
        "pop_days_quantiles": _quantiles(df["pop_days"]) if "pop_days" in df.columns else {},
        "mean_offers_received": _mean_or_none(offers) if offers is not None else None,
    }

    pricing_mix = {}
    if "type_of_contract_pricing_description" in df.columns:
        pricing_mix = Counter(df["type_of_contract_pricing_description"].dropna().astype(str))
    elif "type_of_contract_pricing" in df.columns:
        pricing_mix = Counter(df["type_of_contract_pricing"].dropna().astype(str))

    set_aside_mix = {}
    if "type_set_aside_description" in df.columns:
        set_aside_mix = Counter(df["type_set_aside_description"].dropna().astype(str))

    # Top recipients by award_amount
    top_recs: list[dict[str, Any]] = []
    if "recipient_name" in df.columns and money_col in df.columns:
        g = df.groupby(df["recipient_name"].fillna("UNKNOWN"), dropna=False)[money_col].sum()
        g = g.sort_values(ascending=False).head(15)
        top_recs = [{"recipient_name": str(k), "total_award_amount": float(v)} for k, v in g.items()]

    by_naics: dict[str, Any] = {}
    if "naics_code" in df.columns:
        for code, sub in df.groupby(df["naics_code"].fillna("UNKNOWN")):
            key = str(code)
            by_naics[key] = {
                "count": int(len(sub)),
                "naics_description": None,
                "award_amount_quantiles": _quantiles(sub[money_col]) if money_col in sub.columns else {},
                "pop_days_quantiles": _quantiles(sub["pop_days"]) if "pop_days" in sub.columns else {},
            }
            desc_series = sub["naics_description"].dropna() if "naics_description" in sub.columns else None
            if desc_series is not None and not desc_series.empty:
                by_naics[key]["naics_description"] = str(desc_series.iloc[0])

    return {
        "award_count": len(df),
        "global": global_block,
        "by_naics": by_naics,
        "pricing_mix": dict(pricing_mix),
        "set_aside_mix": dict(set_aside_mix),
        "top_recipients_by_award_amount": top_recs,
    }


def build_features(awards: list[Award]) -> dict[str, Any]:
    return build_features_from_rows([a.to_flat_dict() for a in awards])
