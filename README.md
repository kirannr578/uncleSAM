# sam-estimator-data

> Source: <https://github.com/kirannr578/uncleSAM>

Pull **comparable awarded federal contracts** from the official [USAspending.gov API](https://api.usaspending.gov/) (no API key, no SAM.gov login), normalize them into an estimator-oriented schema, compute aggregate **features** (quantiles, pricing mix, set-aside mix, competition proxies), and expose everything via a **CLI** or optional **MCP server** for a future AI estimator agent.

## Install

```bash
cd sam-estimator-data
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -e .
pip install -e ".[dev]"         # tests
pip install -e ".[mcp]"         # optional MCP server
```

Copy `.env.example` to `.env` if you want to tweak cache path / rate limiting.

## CLI quickstart

```bash
usaspending search --naics 541512 --agency "Department of Defense" ^
  --from 2022-01-01 --to 2025-12-31 --min 500000 --limit 200
```

Artifacts (under `./data`, gitignored):

| Output | Path |
|--------|------|
| Run manifest (filters + options) | `data/raw/<run_id>/meta.json` |
| Normalized table | `data/normalized/<run_id>.parquet` |
| JSON Lines copy | `data/normalized/<run_id>.jsonl` |
| Feature aggregates | `data/features/<run_id>.json` |

- **`run_id`**: SHA-256 (hex) of canonical JSON: filters + `limit` + `sort` + `order`.
- **`--limit 0`**: no cap (fetch all pages until the API reports no next page). Use with care.
- **`--no-enrich`**: skip `GET /api/v2/awards/{id}/` (faster, fewer competition/pricing fields).

Other commands:

```bash
usaspending features <run_id>              # recompute features from parquet
usaspending export <run_id> -f csv -o out.csv
usaspending show-manifest <run_id>
```

### Example filters

- IT services (NAICS 541512), keyword cloud:

  `usaspending search --naics 541512 --keyword "cloud,migration" --limit 100`

- R&D-style PSC (adjust codes to your market):

  `usaspending search --psc R425,R499 --from 2019-01-01 --to 2024-12-31`

- Place of performance:

  `usaspending search --pop-country USA --pop-state VA --limit 150`

## SQLite cache

Responses are cached under `.cache/usaspending_cache.sqlite3` (override with `USASPENDING_CACHE_PATH`). Use `--no-cache` on `search` to force live calls.

## MCP server (optional)

After `pip install -e ".[mcp]"`, run:

```bash
usaspending-mcp
```

Tool: **`search_comparable_contracts`** — wraps the same pipeline as `usaspending search` and returns `{ run_id, award_count, features, sample_awards }` for inline use by MCP-aware clients.

## Normalized `Award` schema (data dictionary)

Fields are merged from `POST /api/v2/search/spending_by_award/` plus optional `GET /api/v2/awards/{generated_internal_id}/`.

| Column | Description |
|--------|-------------|
| `piid` | Procurement instrument identifier (contract family id where applicable). |
| `parent_award_piid` | Parent IDV PIID when present (detail). |
| `generated_unique_award_id` | USAspending stable award hash (detail). |
| `generated_internal_id` | Lookup key from search results. |
| `award_amount` | Prefer `base_and_all_options` from detail; else search **Award Amount**. |
| `total_obligation` | Obligations on the award (detail). |
| `base_exercised_options_val` | Base + exercised options (detail). |
| `base_and_all_options_value` | Base + all options ceiling (detail). |
| `total_outlays` | Outlays when reported (search). |
| `period_of_performance_*` | Start / current end / potential end. |
| `pop_days` | Days between start and current end (derived). |
| `value_per_day` | `award_amount / pop_days` when defined (derived). |
| `type_of_contract_pricing` | FPDS pricing type code (detail). |
| `type_of_contract_pricing_description` | Human-readable pricing type (detail). |
| `contract_award_type` / `award_type` | Procurement labels (search). |
| `number_of_offers_received` | Competition thickness proxy (detail). |
| `extent_competed*` / `solicitation_procedures*` | Full & open / procedures (detail). |
| `type_set_aside*` | Set-aside code + description (detail). |
| `fair_opportunity_limited*` | Fair opportunity fields for IDVs (detail). |
| `small_business_competitive` | FPDS flag (detail). |
| `naics_code` / `naics_description` | NAICS (detail preferred). |
| `product_or_service_code` / `psc_description` | PSC + text (detail). |
| `awarding_*` / `funding_*` | Agency / sub-agency / office (merged). |
| `recipient_name` / `recipient_uei` | Prime recipient. |
| `recipient_business_categories` | Pipe-delimited in flat exports. |
| `recipient_is_small_business` | Derived from business categories when possible. |
| `pop_*` / `primary_place_of_performance` | Geography. |
| `award_description` | Combined description (search + detail). |
| `transaction_description` | PSC description fallback for text features. |
| `action_date` / `date_signed` / `last_modified_date` | Timing fields. |

## Tests

```bash
pytest -q
```

HTTP calls are mocked with **respx**; no live network is required.

## Compliance / usage

Use reasonable **`USASPENDING_PAGE_DELAY_SEC`** values for bulk jobs. This project uses documented public endpoints only (no SAM.gov scraping or credential automation).

## License

MIT
