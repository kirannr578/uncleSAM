"""Normalized award row for downstream estimators."""

from __future__ import annotations

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class Award(BaseModel):
    """Wide schema merging spending-by-award row + award detail enrichment."""

    model_config = {"extra": "ignore"}

    # Identifiers
    piid: str | None = None
    parent_award_piid: str | None = None
    generated_unique_award_id: str | None = Field(
        None, description="USAspending generated award hash (detail lookup key)"
    )
    generated_internal_id: str | None = Field(None, description="From search results")

    # Dollar signals
    award_amount: float | None = None
    total_obligation: float | None = None
    base_exercised_options_val: float | None = None
    base_and_all_options_value: float | None = None
    total_outlays: float | None = None

    # Schedule
    period_of_performance_start: str | None = None
    period_of_performance_current_end: str | None = None
    period_of_performance_potential_end: str | None = None
    pop_days: int | None = None
    value_per_day: float | None = None

    # Pricing / contract type
    type_of_contract_pricing: str | None = None
    type_of_contract_pricing_description: str | None = None
    contract_award_type: str | None = None
    award_type: str | None = None

    # Competition / set-aside (detail)
    number_of_offers_received: str | None = None
    extent_competed: str | None = None
    extent_competed_description: str | None = None
    solicitation_procedures: str | None = None
    solicitation_procedures_description: str | None = None
    type_set_aside: str | None = None
    type_set_aside_description: str | None = None
    fair_opportunity_limited: str | None = None
    fair_opportunity_limited_description: str | None = None
    small_business_competitive: bool | None = None

    # Classification
    naics_code: str | None = None
    naics_description: str | None = None
    product_or_service_code: str | None = None
    psc_description: str | None = None

    # Buyers
    awarding_agency: str | None = None
    awarding_sub_agency: str | None = None
    awarding_office: str | None = None
    funding_agency: str | None = None
    funding_sub_agency: str | None = None

    # Recipient
    recipient_name: str | None = None
    recipient_uei: str | None = None
    recipient_business_categories: list[str] = Field(default_factory=list)
    recipient_is_small_business: bool | None = None

    # Geography (performance)
    pop_country_code: str | None = None
    pop_state_code: str | None = None
    pop_congressional_district: str | None = None
    primary_place_of_performance: str | None = None

    # Text
    award_description: str | None = None
    transaction_description: str | None = None

    # Dates
    action_date: str | None = None
    date_signed: str | None = None
    last_modified_date: str | None = None

    # Raw fragments for debugging / future features
    raw_search_row: dict[str, Any] = Field(default_factory=dict)
    raw_detail: dict[str, Any] | None = None

    def to_flat_dict(self) -> dict[str, Any]:
        d = self.model_dump(mode="json", exclude={"raw_search_row", "raw_detail"})
        d["recipient_business_categories"] = "|".join(self.recipient_business_categories or [])
        return d


def parse_iso_date(s: str | None) -> date | None:
    if not s:
        return None
    s = s.strip()
    if not s:
        return None
    # Handle timestamps like "2016-06-27 00:00:00"
    if " " in s:
        s = s.split()[0]
    try:
        y, m, d = s.split("-")
        return date(int(y), int(m), int(d))
    except Exception:
        return None
