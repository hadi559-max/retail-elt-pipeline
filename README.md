# Brightvale Retail ELT: messy sources in, a tested P&L warehouse out

![dbt](https://img.shields.io/badge/dbt-85%20checks-orange) ![tests](https://img.shields.io/badge/pytest-23%20tests-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey)

![Cover](docs/img/cover.png)

> **Portfolio project on synthetic data.** Brightvale is a made-up US consumer wellness brand. No real company, client or customer data is used.

A production-style ELT pipeline for a brand that sells through three channels: its own online store, 20 retail distributors and a marketplace. It pulls an unreliable orders API and partner file drops into S3, loads them into Postgres, models a monthly P&L with dbt, and runs every day under Airflow.

The sources are messy on purpose. **Seven real-world data problems are planted in the data, and the test suite catches every one of them**, while 77 checks prove the numbers in the marts reconcile to the sources to the cent.

## What it shows

| | |
|---|---|
| **Ingestion** | Incremental API extract with watermark, cursor paging, retries with backoff. Idempotent file landing. |
| **Storage** | One storage interface for Amazon S3, MinIO or a local folder (`STORAGE_BACKEND`). |
| **Loading** | Raw zone keeps every column as text, a load manifest stops double loads, header aliases absorb schema drift. |
| **Modelling** | dbt staging, intermediate and marts: sales fact, P&L, EBIT, price-volume-mix bridge, plan vs actual, field activity, inventory cover, SCD2 price history. |
| **Quality** | 85 dbt checks: uniqueness, relationships, reconciliations, a bridge that must add up, and source audits for each planted problem. |
| **Operations** | Airflow DAG, Docker Compose stack, GitHub Actions CI with a Postgres service, AWS deployment guide. |

## Architecture

```mermaid
flowchart LR
    subgraph Sources
        API["Store orders API<br/>(503s, overlapping pages)"]
        DIST["20 distributor CSV drops"]
        MKT["Marketplace settlements"]
        ERP["ERP / CRM / WMS extracts"]
    end
    subgraph Lake["S3 (or MinIO / local)"]
        RAW["raw/store_orders/"]
        LAND["landing/&lt;source&gt;/"]
    end
    subgraph Warehouse["Postgres"]
        R["raw schema<br/>text columns + load manifest"]
        S["staging<br/>typed, de-duplicated"]
        M["marts<br/>fct_sales, P&L, EBIT, PVM bridge"]
    end
    API -->|extract: watermark + retries| RAW
    DIST & MKT & ERP -->|land: idempotent copy| LAND
    RAW & LAND -->|load: COPY, manifest, header aliases| R
    R -->|dbt| S --> M
    M --> BI["Power BI / AI variance memo"]
    AF(["Airflow: daily 06:00"]) -.-> API & LAND & R & S
```

## The planted problems, and the test that catches each one

| # | Problem in the source | Where it is caught | How it is handled |
|---|---|---|---|
| 1 | The API repeats a record at every page boundary | `audit_api_page_overlap_duplicates` (429 copies) | Staging keeps one copy per order version |
| 2 | Orders change status days later (returned, cancelled) | `audit_late_status_changes` (4,230 orders) | Staging keeps the latest version; only completed orders carry revenue |
| 3 | Lowercase or missing ship-to state codes | `audit_bad_state_codes`, `not_null` warning | Upper-cased; missing states go to territory `UNK` and are reported |
| 4 | A distributor renames `ship_date` to `ship_dt` mid-year | `audit_schema_drift` (6 files) | Loader maps the alias; `not_null` on ship_date proves it |
| 5 | A month's file is re-sent under a new name | `audit_duplicate_files` (same SHA-256) | Staging de-duplicates on distributor, document and SKU |
| 6 | Marketplace money as text (`"$1,234.56"`), SKUs with trailing spaces | `audit_money_as_text` | `to_money()` macro and trimming; settlement total reconciles to the cent |
| 7 | Credit memos with negative quantities | `credit_memos_are_negative_and_invoices_positive` | Kept as negative sales so returns reduce revenue |

Audits run as warnings, so a bad partner file is reported without stopping the daily run. Everything downstream is an error-level test.

## The business stories hidden in the data

The generator also plants five business events (in `ground_truth.json`) that the marts surface and the AI variance investigator is scored against:

- **Pacific Northwest** retail falls about 40% against plan from September 2026 after a distributor loses a chain.
- **Fall Immunity Push** cuts Immunity prices 15% online and on the marketplace in October and November.
- **Starter Kits** grow fast on the marketplace from August, pulling gross margin down through mix (44.8% in June to 41.0% in November).
- **Freight** costs jump about 40% from October.
- **Texas** retail falls about 17% against plan in November after two field reps leave.

## Run it

**Docker (everything, including Airflow and MinIO):**
```bash
make up          # Postgres, MinIO, mock API, Airflow at http://localhost:8080 (admin / admin)
```

**Laptop, no Docker (needs Python 3.11+ and a Postgres):**
```bash
make install
make generate    # 35 months of source data, about 2 minutes
make api         # in a second terminal
make run         # two incremental runs, a month apart
make dbt         # build, price snapshot and all checks
make test        # unit tests
```

**Real AWS:** see [docs/aws-deploy.md](docs/aws-deploy.md) (S3 + RDS Postgres + MWAA or a single EC2 box, with a cost estimate).

## Project layout

```
src/pipeline/
  generator/   synthetic company, demand cube, planted stories and problems
  mock_api/    FastAPI orders API with faults
  extract/     API extractor and partner file landing
  storage/     S3 / MinIO / local object store
  load/        Postgres loader with manifest and schema-drift handling
dbt/           models, snapshots, generic and singular tests
airflow/dags/  daily DAG
tests/         pytest unit tests (moto for S3, FastAPI test client)
```

## Numbers from a full run

- 821 files and 368,795 raw rows loaded in about 20 seconds on a laptop.
- 366,896 sale lines in `fct_sales` across 3 channels, 12 territories and 40 SKUs.
- 85 dbt nodes: 77 pass, 8 warnings (the audits above), 0 errors.

## Licence

MIT. Built by Hadi Ahamed as a portfolio project.
