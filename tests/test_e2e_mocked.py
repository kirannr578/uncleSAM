"""End-to-end ``run_search_core`` with HTTP mocked via respx."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import pytest
import respx

from usaspending_agent import cli as cli_mod
from usaspending_agent.api_client import UsaSpendingClient as OrigClient
from usaspending_agent.cli import run_search_core
from usaspending_agent.filters import SpendingByAwardFilters, TimePeriod

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def _env(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("USASPENDING_CACHE_PATH", str(tmp_path / "cache.sqlite"))
    monkeypatch.setenv("USASPENDING_PAGE_DELAY_SEC", "0")


def test_run_search_core_writes_artifacts(monkeypatch: pytest.MonkeyPatch) -> None:
    p1 = json.loads((FIXTURES / "spending_by_award_page1.json").read_text())
    p2 = json.loads((FIXTURES / "spending_by_award_page2.json").read_text())
    detail = json.loads((FIXTURES / "award_detail.json").read_text())

    filters = SpendingByAwardFilters(
        award_type_codes=["A", "B", "C", "D"],
        time_period=[TimePeriod(start_date="2020-01-01", end_date="2025-01-01")],
    )

    post_calls = {"n": 0}

    def post_side_effect(request: httpx.Request) -> httpx.Response:
        post_calls["n"] += 1
        if post_calls["n"] == 1:
            return httpx.Response(200, json=p1)
        return httpx.Response(200, json=p2)

    transport = httpx.HTTPTransport(retries=0)
    raw_http = httpx.Client(
        transport=transport,
        base_url="https://api.usaspending.gov",
        timeout=30,
    )

    def client_factory(*args, **kwargs):  # type: ignore[no-untyped-def]
        kwargs["http_client"] = raw_http
        return OrigClient(*args, **kwargs)

    monkeypatch.setattr(cli_mod, "UsaSpendingClient", client_factory)

    with respx.mock(assert_all_called=False) as router:
        router.post("https://api.usaspending.gov/api/v2/search/spending_by_award_count/").respond(
            200, json={"results": []}
        )
        router.post("https://api.usaspending.gov/api/v2/search/spending_by_award/").mock(
            side_effect=post_side_effect
        )
        router.get(
            "https://api.usaspending.gov/api/v2/awards/CONT_AWD_ABC123_TEST_9700/"
        ).respond(200, json=detail)
        router.get("https://api.usaspending.gov/api/v2/awards/CONT_AWD_XYZ999_TEST_9700/").respond(
            200, json={}
        )

        try:
            run_id, awards, feat = run_search_core(
                filters=filters,
                limit_records=10,
                page_size=50,
                sort=None,
                order="desc",
                enrich=True,
                use_cache=False,
                verbose=False,
            )
        finally:
            raw_http.close()

    assert len(awards) == 2
    assert feat["award_count"] == 2
    assert (Path("data/normalized") / f"{run_id}.parquet").exists()
    assert (Path("data/features") / f"{run_id}.json").exists()
