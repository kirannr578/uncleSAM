import pytest

from usaspending_agent.features import build_features_from_rows


def test_features_empty() -> None:
    f = build_features_from_rows([])
    assert f["award_count"] == 0


def test_features_quantiles_and_mix() -> None:
    rows = [
        {
            "award_amount": 100.0,
            "pop_days": 100,
            "naics_code": "541512",
            "naics_description": "IT",
            "recipient_name": "A",
            "type_of_contract_pricing_description": "FIRM FIXED PRICE",
            "type_set_aside_description": "NO SET ASIDE USED.",
            "number_of_offers_received": "2",
        },
        {
            "award_amount": 1000.0,
            "pop_days": 200,
            "naics_code": "541512",
            "naics_description": "IT",
            "recipient_name": "B",
            "type_of_contract_pricing_description": "TIME AND MATERIALS",
            "type_set_aside_description": "SMALL BUSINESS SET ASIDE",
            "number_of_offers_received": "5",
        },
    ]
    f = build_features_from_rows(rows)
    assert f["award_count"] == 2
    assert f["global"]["award_amount_quantiles"]["p50"] is not None
    assert "FIRM FIXED PRICE" in f["pricing_mix"]
    assert f["by_naics"]["541512"]["count"] == 2
    assert f["mean_offers_received"] == pytest.approx(3.5)
