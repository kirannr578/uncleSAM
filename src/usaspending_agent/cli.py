"""Typer CLI for USAspending comparables."""

from __future__ import annotations

import json
import logging
import sys
from typing import Annotated, Any, Optional

import pandas as pd
import typer
from rich.console import Console
from rich.logging import RichHandler

from usaspending_agent.api_client import UsaSpendingClient
from usaspending_agent.cache import SqliteCache
from usaspending_agent.config import cache_path, features_dir, normalized_dir, raw_dir
from usaspending_agent.filters import (
    AgencyObject,
    AwardAmounts,
    DEFAULT_PROCUREMENT_AWARD_TYPES,
    NaicsCodes,
    SpendingByAwardFilters,
    SpendingByAwardRequest,
    TimePeriod,
    default_spending_fields,
)
from usaspending_agent.features import build_features, build_features_from_rows
from usaspending_agent.normalize import merge_award_detail, normalize_search_row
from usaspending_agent.schema import Award
from usaspending_agent.runs import (
    compute_run_id,
    features_json_path,
    load_manifest,
    normalized_jsonl_path,
    normalized_parquet_path,
    write_manifest,
)

app = typer.Typer(no_args_is_help=True, rich_markup_mode="rich")
console = Console(stderr=True)


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(message)s",
        datefmt="[%X]",
        handlers=[RichHandler(console=console, rich_tracebacks=True)],
    )


def _split_csv(val: str | None) -> list[str]:
    if not val:
        return []
    return [x.strip() for x in val.split(",") if x.strip()]


def _build_filters(
    *,
    naics: str | None,
    psc: str | None,
    agency: str | None,
    funding_agency: str | None,
    keyword: str | None,
    keywords: list[str],
    description: str | None,
    date_from: str,
    date_to: str,
    min_amount: float | None,
    max_amount: float | None,
    pop_state: str | None,
    pop_country: str | None,
    award_types: str | None,
    recipient: str | None,
) -> SpendingByAwardFilters:
    codes = _split_csv(award_types) or list(DEFAULT_PROCUREMENT_AWARD_TYPES)

    naics_codes = None
    req = _split_csv(naics)
    if req:
        naics_codes = NaicsCodes(require=req)

    psc_codes = _split_csv(psc) or None

    agencies: list[AgencyObject] = []
    if agency:
        agencies.append(AgencyObject(type="awarding", tier="toptier", name=agency))
    if funding_agency:
        agencies.append(AgencyObject(type="funding", tier="toptier", name=funding_agency))

    award_amounts = None
    if min_amount is not None or max_amount is not None:
        award_amounts = [AwardAmounts(lower_bound=min_amount, upper_bound=max_amount)]

    kw_list = list(keywords)
    if keyword:
        kw_list.extend(_split_csv(keyword))
    kw_list = [k for k in kw_list if k]

    pop_locs = None
    if pop_state or pop_country:
        loc: dict[str, Any] = {}
        if pop_country:
            loc["country"] = pop_country
        if pop_state:
            loc["state"] = pop_state
        pop_locs = [loc]

    recipient_search = _split_csv(recipient) or None

    return SpendingByAwardFilters(
        award_type_codes=codes,
        time_period=[TimePeriod(start_date=date_from, end_date=date_to)],
        keywords=kw_list or None,
        description=description,
        naics_codes=naics_codes,
        psc_codes=psc_codes,
        agencies=agencies or None,
        award_amounts=award_amounts,
        place_of_performance_locations=pop_locs,
        recipient_search_text=recipient_search,
    )


def run_search_core(
    *,
    filters: SpendingByAwardFilters,
    limit_records: int | None,
    page_size: int,
    sort: str | None,
    order: str,
    enrich: bool,
    use_cache: bool,
    verbose: bool = False,
) -> tuple[str, list[Award], dict[str, Any]]:
    """Execute search + optional enrichment + write artifacts. ``limit_records=None`` means no cap."""

    _setup_logging(verbose)
    raw_dir().mkdir(parents=True, exist_ok=True)
    normalized_dir().mkdir(parents=True, exist_ok=True)
    features_dir().mkdir(parents=True, exist_ok=True)

    fields = default_spending_fields()
    order_safe = order if order in ("asc", "desc") else "desc"
    run_id = compute_run_id(filters, limit=limit_records, sort=sort, order=order_safe)

    write_manifest(
        run_id,
        filters=filters,
        fields=fields,
        limit=limit_records,
        sort=sort,
        order=order_safe,
        enrich=enrich,
    )

    req = SpendingByAwardRequest(
        filters=filters,
        fields=fields,
        limit=page_size,
        page=1,
        order=order_safe,  # type: ignore[arg-type]
        sort=sort,
    )

    cache = SqliteCache(cache_path())

    with UsaSpendingClient(cache=cache) as client:
        try:
            counts = client.spending_by_award_count(filters.to_api_dict(), use_cache=use_cache)
            logging.info("spending_by_award_count: %s", json.dumps(counts)[:2000])
        except Exception as e:
            logging.warning("Count preflight failed (continuing): %s", e)

        rows: list[dict[str, Any]] = []
        for row in client.iter_spending_by_award(req, max_records=limit_records, use_cache=use_cache):
            rows.append(row)

        ids = []
        seen: set[str] = set()
        for r in rows:
            gid = r.get("generated_internal_id")
            if gid and gid not in seen:
                seen.add(gid)
                ids.append(str(gid))

        details: dict[str, dict[str, Any]] = {}
        if enrich and ids:
            details = client.fetch_award_details(ids, use_cache=use_cache)

    awards: list[Award] = []
    for r in rows:
        base = normalize_search_row(r)
        gid = base.generated_internal_id
        merged = merge_award_detail(base, details.get(gid) if gid else None)
        awards.append(merged)

    df = pd.DataFrame([a.to_flat_dict() for a in awards])
    df.to_parquet(normalized_parquet_path(run_id), index=False)

    jl_path = normalized_jsonl_path(run_id)
    with jl_path.open("w", encoding="utf-8") as fh:
        for a in awards:
            fh.write(json.dumps(a.to_flat_dict()) + "\n")

    feat = build_features(awards)
    features_json_path(run_id).write_text(json.dumps(feat, indent=2), encoding="utf-8")

    return run_id, awards, feat


@app.command()
def search(
    date_from: Annotated[str, typer.Option("--from", help="Start date YYYY-MM-DD")] = "2020-01-01",
    date_to: Annotated[str, typer.Option("--to", help="End date YYYY-MM-DD")] = "2025-12-31",
    naics: Annotated[str | None, typer.Option(help="Comma-separated NAICS codes")] = None,
    psc: Annotated[str | None, typer.Option(help="Comma-separated PSC codes")] = None,
    agency: Annotated[
        str | None,
        typer.Option(help='Awarding agency toptier name, e.g. "Department of Defense"'),
    ] = None,
    funding_agency: Annotated[str | None, typer.Option(help="Funding agency toptier name")] = None,
    keyword: Annotated[str | None, typer.Option(help="Comma-separated keywords")] = None,
    keywords: Annotated[
        Optional[list[str]],
        typer.Option("--kw", help="Repeatable keyword"),
    ] = None,
    description: Annotated[str | None, typer.Option(help="Description contains")] = None,
    recipient: Annotated[str | None, typer.Option(help="Recipient name / UEI fragment")] = None,
    min_amount: Annotated[float | None, typer.Option("--min", help="Minimum award amount")] = None,
    max_amount: Annotated[float | None, typer.Option("--max", help="Maximum award amount")] = None,
    pop_state: Annotated[str | None, typer.Option(help="Place of performance state (e.g. VA)")] = None,
    pop_country: Annotated[str | None, typer.Option(help="PoP country code (e.g. USA)")] = None,
    award_types: Annotated[
        str | None,
        typer.Option(help="Comma-separated award type codes (default: procurement + IDVs)"),
    ] = None,
    limit: Annotated[int, typer.Option(help="Max awards to fetch; use 0 for no limit")] = 500,
    page_size: Annotated[int, typer.Option(help="API page size")] = 50,
    sort: Annotated[str | None, typer.Option(help='Sort field e.g. "Award Amount"')] = None,
    order: Annotated[str, typer.Option(help="asc or desc")] = "desc",
    enrich: Annotated[
        bool,
        typer.Option("--enrich/--no-enrich", help="Fetch GET /awards/{id}/ for each row"),
    ] = True,
    no_cache: Annotated[bool, typer.Option(help="Bypass SQLite cache")] = False,
    verbose: Annotated[bool, typer.Option("--verbose", "-v")] = False,
) -> None:
    """Pull comparable awards; writes manifest, parquet (+ optional jsonl), and features JSON."""

    _setup_logging(verbose)

    filters = _build_filters(
        naics=naics,
        psc=psc,
        agency=agency,
        funding_agency=funding_agency,
        keyword=keyword,
        keywords=list(keywords or []),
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
    use_cache = not no_cache

    run_id, awards, _feat = run_search_core(
        filters=filters,
        limit_records=limit_records,
        page_size=page_size,
        sort=sort,
        order=order,
        enrich=enrich,
        use_cache=use_cache,
        verbose=verbose,
    )

    console.print(f"[bold]run_id[/bold]: {run_id}")
    console.print(f"[green]Fetched[/green] {len(awards)} awards")
    console.print(f"[green]Wrote[/green] {normalized_parquet_path(run_id)}")
    console.print(f"[green]Wrote[/green] {normalized_jsonl_path(run_id)}")
    console.print(f"[green]Wrote[/green] {features_json_path(run_id)}")


@app.command("features")
def features_cmd(
    run_id: str = typer.Argument(..., help="Run id from `search`"),
    verbose: Annotated[bool, typer.Option("-v")] = False,
) -> None:
    """Recompute feature JSON from an existing normalized parquet run."""

    _setup_logging(verbose)
    pq = normalized_parquet_path(run_id)
    if not pq.exists():
        console.print(f"[red]Missing[/red] {pq}", file=sys.stderr)
        raise typer.Exit(code=1)

    df = pd.read_parquet(pq)
    df = df.where(pd.notnull(df), None)
    feat = build_features_from_rows(df.to_dict(orient="records"))
    path = features_json_path(run_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(feat, indent=2), encoding="utf-8")
    console.print(f"[green]Wrote[/green] {path}")


@app.command()
def export(
    run_id: str = typer.Argument(...),
    fmt: Annotated[str, typer.Option("--format", "-f", help="csv|parquet|jsonl")] = "csv",
    output: Annotated[str | None, typer.Option("-o", help="Output path")] = None,
    verbose: Annotated[bool, typer.Option("-v")] = False,
) -> None:
    """Export normalized run to CSV / Parquet / JSONL."""

    _setup_logging(verbose)
    pq = normalized_parquet_path(run_id)
    if not pq.exists():
        console.print(f"[red]Missing[/red] {pq}", file=sys.stderr)
        raise typer.Exit(code=1)

    df = pd.read_parquet(pq)
    fmt_l = fmt.lower()
    if fmt_l == "parquet":
        out = output or str(normalized_parquet_path(run_id))
        df.to_parquet(out, index=False)
    elif fmt_l == "csv":
        out = output or str(normalized_dir() / f"{run_id}.csv")
        df.to_csv(out, index=False)
    elif fmt_l == "jsonl":
        out = output or str(normalized_jsonl_path(run_id))
        df.to_json(out, orient="records", lines=True)
    else:
        console.print(f"[red]Unknown format[/red] {fmt}", file=sys.stderr)
        raise typer.Exit(code=1)

    console.print(f"[green]Exported[/green] {out}")


@app.command("show-manifest")
def show_manifest(run_id: str = typer.Argument(...)) -> None:
    """Print meta.json for a run."""

    m = load_manifest(run_id)
    console.print_json(data=m)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
