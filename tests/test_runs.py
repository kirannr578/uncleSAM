from usaspending_agent.filters import DEFAULT_PROCUREMENT_AWARD_TYPES, SpendingByAwardFilters, TimePeriod
from usaspending_agent.runs import compute_run_id


def test_run_id_deterministic() -> None:
    f = SpendingByAwardFilters(
        award_type_codes=list(DEFAULT_PROCUREMENT_AWARD_TYPES),
        time_period=[TimePeriod(start_date="2020-01-01", end_date="2021-01-01")],
        naics_codes=None,
    )
    a = compute_run_id(f, limit=100, sort="Award Amount", order="desc")
    b = compute_run_id(f, limit=100, sort="Award Amount", order="desc")
    assert a == b
    c = compute_run_id(f, limit=101, sort="Award Amount", order="desc")
    assert c != a
