import json
from pathlib import Path

from usaspending_agent.normalize import merge_award_detail, normalize_search_row

FIXTURES = Path(__file__).parent / "fixtures"


def test_normalize_search_row_basic() -> None:
    row = json.loads((FIXTURES / "spending_by_award_page1.json").read_text())["results"][0]
    a = normalize_search_row(row)
    assert a.piid == "ABC123"
    assert a.generated_internal_id == "CONT_AWD_ABC123_TEST_9700"
    assert a.award_amount == 120_000.0
    assert a.pop_days == 365
    assert a.naics_code == "541512"


def test_merge_detail_overlays() -> None:
    row = json.loads((FIXTURES / "spending_by_award_page1.json").read_text())["results"][0]
    detail = json.loads((FIXTURES / "award_detail.json").read_text())
    base = normalize_search_row(row)
    merged = merge_award_detail(base, detail)
    assert merged.generated_unique_award_id == "CONT_AWD_ABC123_TEST_9700"
    assert merged.type_of_contract_pricing_description == "FIRM FIXED PRICE"
    assert merged.number_of_offers_received == "3"
    assert merged.recipient_is_small_business is True
