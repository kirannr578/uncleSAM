"""Map spending-by-award rows + optional award detail into `Award`."""

from __future__ import annotations

from typing import Any

from usaspending_agent.schema import Award, parse_iso_date


def _fnum(v: Any) -> float | None:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    try:
        return float(str(v).replace(",", ""))
    except Exception:
        return None


def _small_biz_from_categories(cats: list[str] | None) -> bool | None:
    if not cats:
        return None
    lowered = [c.lower() for c in cats]
    if any("small business" in c for c in lowered):
        return True
    if any("not designated a small business" in c for c in lowered):
        return False
    return None


def normalize_search_row(row: dict[str, Any]) -> Award:
    """Build Award from a spending_by_award result row (before detail enrichment)."""

    award_amount = _fnum(row.get("Award Amount"))
    total_outlays = _fnum(row.get("Total Outlays"))

    pop_start = row.get("Period of Performance Start Date") or row.get("Start Date")
    pop_end = row.get("Period of Performance Current End Date") or row.get("End Date")

    d0 = parse_iso_date(str(pop_start) if pop_start else None)
    d1 = parse_iso_date(str(pop_end) if pop_end else None)
    pop_days = None
    if d0 and d1:
        pop_days = max((d1 - d0).days, 0)

    value_per_day = None
    if award_amount is not None and pop_days and pop_days > 0:
        value_per_day = award_amount / pop_days

    state_code = row.get("Place of Performance State Code")
    if state_code is not None:
        state_code = str(state_code)

    return Award(
        piid=row.get("Award ID"),
        generated_internal_id=row.get("generated_internal_id"),
        award_amount=award_amount,
        total_outlays=total_outlays,
        contract_award_type=row.get("Contract Award Type"),
        award_type=row.get("Award Type"),
        naics_code=str(row["NAICS"]) if row.get("NAICS") not in (None, "") else None,
        product_or_service_code=str(row["PSC"]) if row.get("PSC") not in (None, "") else None,
        awarding_agency=row.get("Awarding Agency"),
        awarding_sub_agency=row.get("Awarding Sub Agency"),
        funding_agency=row.get("Funding Agency"),
        funding_sub_agency=row.get("Funding Sub Agency"),
        recipient_name=row.get("Recipient Name"),
        recipient_uei=row.get("Recipient UEI"),
        period_of_performance_start=str(pop_start) if pop_start else None,
        period_of_performance_current_end=str(pop_end) if pop_end else None,
        pop_days=pop_days,
        value_per_day=value_per_day,
        pop_country_code=str(row["Place of Performance Country Code"])
        if row.get("Place of Performance Country Code") not in (None, "")
        else None,
        pop_state_code=state_code,
        primary_place_of_performance=row.get("Primary Place of Performance"),
        award_description=row.get("Description"),
        last_modified_date=row.get("Last Modified Date"),
        action_date=row.get("Base Obligation Date"),
        raw_search_row=dict(row),
    )


def merge_award_detail(award: Award, detail: dict[str, Any] | None) -> Award:
    """Overlay GET /awards/{id}/ payload onto Award."""

    if not detail:
        return award

    ltd = detail.get("latest_transaction_contract_data") or {}
    pop = detail.get("period_of_performance") or {}
    rec = detail.get("recipient") or {}
    rec_loc = rec.get("location") or {}

    aa = detail.get("awarding_agency") or {}
    fa = detail.get("funding_agency") or {}

    cats = rec.get("business_categories") or []
    if isinstance(cats, list):
        biz_cats = [str(c) for c in cats]
    else:
        biz_cats = []

    parent = detail.get("parent_award") or {}

    pop_start = pop.get("start_date") or award.period_of_performance_start
    pop_end = pop.get("end_date") or award.period_of_performance_current_end
    pop_potential = pop.get("potential_end_date")

    d0 = parse_iso_date(str(pop_start) if pop_start else None)
    d1 = parse_iso_date(str(pop_end) if pop_end else None)
    pop_days = award.pop_days
    if d0 and d1:
        pop_days = max((d1 - d0).days, 0)

    detail_amt = _fnum(detail.get("base_and_all_options"))
    award_amt = detail_amt if detail_amt is not None else award.award_amount

    value_per_day = None
    if award_amt is not None and pop_days and pop_days > 0:
        value_per_day = award_amt / pop_days

    small_from_detail = ltd.get("small_business_competitive")
    recipient_sb = _small_biz_from_categories(biz_cats)

    merged = award.model_copy(
        update={
            "piid": detail.get("piid") or award.piid,
            "parent_award_piid": parent.get("piid"),
            "generated_unique_award_id": detail.get("generated_unique_award_id"),
            "total_obligation": _fnum(detail.get("total_obligation")),
            "base_exercised_options_val": _fnum(detail.get("base_exercised_options")),
            "base_and_all_options_value": _fnum(detail.get("base_and_all_options")),
            "period_of_performance_start": str(pop_start) if pop_start else None,
            "period_of_performance_current_end": str(pop_end) if pop_end else None,
            "period_of_performance_potential_end": str(pop_potential) if pop_potential else None,
            "pop_days": pop_days,
            "value_per_day": value_per_day,
            "type_of_contract_pricing": ltd.get("type_of_contract_pricing"),
            "type_of_contract_pricing_description": ltd.get("type_of_contract_pricing_description"),
            "number_of_offers_received": str(ltd["number_of_offers_received"])
            if ltd.get("number_of_offers_received") not in (None, "")
            else None,
            "extent_competed": ltd.get("extent_competed"),
            "extent_competed_description": ltd.get("extent_competed_description"),
            "solicitation_procedures": ltd.get("solicitation_procedures"),
            "solicitation_procedures_description": ltd.get("solicitation_procedures_description"),
            "type_set_aside": ltd.get("type_set_aside"),
            "type_set_aside_description": ltd.get("type_set_aside_description"),
            "fair_opportunity_limited": ltd.get("fair_opportunity_limited"),
            "fair_opportunity_limited_description": ltd.get("fair_opportunity_limited_description"),
            "small_business_competitive": small_from_detail
            if isinstance(small_from_detail, bool)
            else award.small_business_competitive,
            "naics_code": str(ltd["naics"]) if ltd.get("naics") not in (None, "") else award.naics_code,
            "naics_description": ltd.get("naics_description") or award.naics_description,
            "product_or_service_code": str(ltd["product_or_service_code"])
            if ltd.get("product_or_service_code") not in (None, "")
            else award.product_or_service_code,
            "psc_description": ltd.get("product_or_service_description") or award.psc_description,
            "awarding_agency": (aa.get("toptier_agency") or {}).get("name") or award.awarding_agency,
            "awarding_sub_agency": (aa.get("subtier_agency") or {}).get("name") or award.awarding_sub_agency,
            "awarding_office": aa.get("office_agency_name"),
            "funding_agency": (fa.get("toptier_agency") or {}).get("name") or award.funding_agency,
            "funding_sub_agency": (fa.get("subtier_agency") or {}).get("name") or award.funding_sub_agency,
            "recipient_name": rec.get("recipient_name") or award.recipient_name,
            "recipient_uei": rec.get("recipient_uei") or award.recipient_uei,
            "recipient_business_categories": biz_cats,
            "recipient_is_small_business": recipient_sb,
            "pop_country_code": rec_loc.get("location_country_code") or award.pop_country_code,
            "pop_state_code": rec_loc.get("state_code") or award.pop_state_code,
            "pop_congressional_district": rec_loc.get("congressional_code"),
            "award_description": detail.get("description") or award.award_description,
            "date_signed": detail.get("date_signed"),
            "transaction_description": ltd.get("product_or_service_description"),
            "raw_detail": detail,
        }
    )
    return merged
