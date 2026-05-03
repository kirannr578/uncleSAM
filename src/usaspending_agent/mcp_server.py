"""Optional MCP server (requires ``pip install 'sam-estimator-data[mcp]'``)."""

from __future__ import annotations

from typing import Any

from usaspending_agent.cli import _build_filters, run_search_core


def _split_kw(keywords_csv: str | None) -> list[str]:
    if not keywords_csv:
        return []
    return [x.strip() for x in keywords_csv.split(",") if x.strip()]


def main() -> None:
    try:
        from fastmcp import FastMCP
    except ImportError as e:
        raise SystemExit(
            "fastmcp is not installed. Install MCP extras: pip install 'sam-estimator-data[mcp]'"
        ) from e

    mcp = FastMCP("usaspending-comparables")

    @mcp.tool()
    def search_comparable_contracts(
        date_from: str = "2020-01-01",
        date_to: str = "2025-12-31",
        naics: str | None = None,
        psc: str | None = None,
        agency: str | None = None,
        funding_agency: str | None = None,
        keyword: str | None = None,
        keywords_csv: str | None = None,
        description: str | None = None,
        recipient: str | None = None,
        min_amount: float | None = None,
        max_amount: float | None = None,
        pop_state: str | None = None,
        pop_country: str | None = None,
        award_types: str | None = None,
        limit: int = 50,
        page_size: int = 50,
        enrich: bool = True,
    ) -> dict[str, Any]:
        """Pull comparable federal awards from USAspending and return aggregates plus a sample of rows."""

        kw_extra = _split_kw(keywords_csv)
        filters = _build_filters(
            naics=naics,
            psc=psc,
            agency=agency,
            funding_agency=funding_agency,
            keyword=keyword,
            keywords=kw_extra,
            description=description,
            date_from=date_from,
            date_to=date_to,
            min_amount=min_amount,
            max_amount=max_amount,
            pop_state=pop_state,
            pop_country=pop_country,
            award_types=award_types,
            recipient=recipient,
        )
        limit_records = None if limit == 0 else limit
        run_id, awards, feat = run_search_core(
            filters=filters,
            limit_records=limit_records,
            page_size=page_size,
            sort=None,
            order="desc",
            enrich=enrich,
            use_cache=True,
            verbose=False,
        )
        return {
            "run_id": run_id,
            "award_count": len(awards),
            "features": feat,
            "sample_awards": [a.to_flat_dict() for a in awards[:25]],
        }

    mcp.run()
