"""Pydantic models for USAspending AdvancedFilterObject + spending-by-award request."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TimePeriod(BaseModel):
    """Award search time window (calendar dates per USAspending award search)."""

    start_date: str = Field(..., description="YYYY-MM-DD")
    end_date: str = Field(..., description="YYYY-MM-DD")


class NaicsCodes(BaseModel):
    require: list[str] | None = None
    exclude: list[str] | None = None


class AgencyObject(BaseModel):
    type: Literal["awarding", "funding"]
    tier: Literal["toptier", "subtier"]
    name: str
    toptier_name: str | None = None


class AwardAmounts(BaseModel):
    lower_bound: float | None = None
    upper_bound: float | None = None


class SpendingByAwardFilters(BaseModel):
    """Subset of AdvancedFilterObject used for procurement comparables."""

    award_type_codes: list[str]
    time_period: list[TimePeriod] | None = None
    keywords: list[str] | None = None
    description: str | None = None
    naics_codes: NaicsCodes | None = None
    # Legacy list of PSC strings is widely supported (e.g. ["R425", "R499"])
    psc_codes: list[str] | None = None
    agencies: list[AgencyObject] | None = None
    award_amounts: list[AwardAmounts] | None = None
    place_of_performance_locations: list[dict[str, Any]] | None = None
    recipient_search_text: list[str] | None = None
    contract_pricing_type_codes: list[str] | None = None
    set_aside_type_codes: list[str] | None = None
    extent_competed_type_codes: list[str] | None = None

    def to_api_dict(self) -> dict[str, Any]:
        """Serialize for POST body `filters` key."""
        return self.model_dump(mode="json", exclude_none=True)


DEFAULT_PROCUREMENT_AWARD_TYPES: list[str] = [
    "A",
    "B",
    "C",
    "D",
    "IDV_A",
    "IDV_B",
    "IDV_B_A",
    "IDV_B_B",
    "IDV_B_C",
    "IDV_C",
    "IDV_D",
    "IDV_E",
]


class SpendingByAwardRequest(BaseModel):
    filters: SpendingByAwardFilters
    fields: list[str]
    limit: int = 50
    page: int = 1
    order: Literal["asc", "desc"] = "desc"
    sort: str | None = None
    subawards: bool = False
    spending_level: Literal["awards", "subawards"] = "awards"

    def to_api_dict(self) -> dict[str, Any]:
        body = self.model_dump(mode="json", exclude_none=True)
        # Flatten nested filters for API
        body["filters"] = self.filters.to_api_dict()
        return body


def default_spending_fields() -> list[str]:
    """Fields valid for contract + IDV award searches."""
    return [
        "Award ID",
        "Recipient Name",
        "Recipient UEI",
        "Awarding Agency",
        "Awarding Agency Code",
        "Awarding Sub Agency",
        "Awarding Sub Agency Code",
        "Funding Agency",
        "Funding Agency Code",
        "Funding Sub Agency",
        "Funding Sub Agency Code",
        "Description",
        "generated_internal_id",
        "Start Date",
        "End Date",
        "Period of Performance Start Date",
        "Period of Performance Current End Date",
        "Award Amount",
        "Total Outlays",
        "Contract Award Type",
        "Award Type",
        "NAICS",
        "PSC",
        "Place of Performance State Code",
        "Place of Performance Country Code",
        "Primary Place of Performance",
        "Last Modified Date",
        "Base Obligation Date",
    ]
