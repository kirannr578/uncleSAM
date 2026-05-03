import json
from pathlib import Path

import httpx
import pytest
import respx

from usaspending_agent.api_client import UsaSpendingClient
from usaspending_agent.cache import SqliteCache
from usaspending_agent.filters import SpendingByAwardFilters, SpendingByAwardRequest, TimePeriod

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _no_page_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("usaspending_agent.api_client.page_delay_sec", lambda: 0.0)


def test_iter_spending_by_award_pagination(tmp_path: Path) -> None:
    p1 = json.loads((FIXTURES / "spending_by_award_page1.json").read_text())
    p2 = json.loads((FIXTURES / "spending_by_award_page2.json").read_text())

    filters = SpendingByAwardFilters(
        award_type_codes=["A", "B", "C", "D"],
        time_period=[TimePeriod(start_date="2020-01-01", end_date="2025-01-01")],
    )
    req = SpendingByAwardRequest(filters=filters, fields=["Award ID", "generated_internal_id"], limit=50)

    calls = {"n": 0}

    def side_effect(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, json=p1)
        return httpx.Response(200, json=p2)

    cache = SqliteCache(tmp_path / "c.sqlite")
    with respx.mock(assert_all_called=False) as router:
        router.post("https://api.usaspending.gov/api/v2/search/spending_by_award/").mock(
            side_effect=side_effect
        )
        transport = httpx.HTTPTransport(retries=0)
        with httpx.Client(
            transport=transport,
            base_url="https://api.usaspending.gov",
            timeout=30,
        ) as raw_http:
            client = UsaSpendingClient(cache=cache, http_client=raw_http)
            rows = list(client.iter_spending_by_award(req, max_records=10, use_cache=False))

    assert len(rows) == 2
    assert calls["n"] == 2
