# Implementation Plan: MVP-1 End-to-End Finance Pipeline

**Branch**: `001-mvp1-finance-pipeline` | **Date**: 2026-06-13 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-mvp1-finance-pipeline/spec.md`

**Note**: This plan is produced by `/speckit-plan`. Design artifacts are in this directory. Implementation tasks are in `tasks.md` (produced by `/speckit-tasks`).

---

## Summary

Build a complete personal finance data pipeline on Databricks Free Edition: ABN AMRO CAMT.053 XML files are dropped into a Databricks Volume, automatically ingested via Lakeflow Spark Declarative Pipelines (Auto Loader + plugin parser), validated against a checked-in source contract, transformed by dbt into a Kimball star schema, and visualized in a Databricks AI/BI Dashboard showing spending by category over time. The pipeline is event-driven (file-arrival trigger; fires within seconds of file drop, batching files within a 60-second window into one run), idempotent (Auto Loader checkpoint prevents file reprocessing; `source_row_hash` is used for cross-file dedup in `fact_transaction`), DQ-gated at every layer, and deployed to isolated dev and prod environments via Databricks Asset Bundles and GitHub Actions CI. A seeded synthetic CAMT.053 generator makes the repo runnable by any stranger with a Databricks Free Edition account. Three ADRs document architecture, schema evolution, and secrets management.

---

## Technical Context

**Language/Version**: Python 3.11+ (Lakeflow pipeline + synthetic data generator); SQL (dbt models); YAML (DAB resources, dbt schema, source contracts)

**Toolchain Registry**: External CLI tools and system dependencies used in scripts, CI, and docs.

| Tool | Install method | Version constraint | Verify command |
|------|---------------|-------------------|----------------|
| `uv` | `astral-sh/setup-uv@v5` GitHub Action (CI); standalone installer (local, see [astral.sh/uv](https://astral.sh/uv)) | ≥ 0.9 | `uv --version` |
| Databricks CLI | curl installer (`install.sh` from `databricks/setup-cli`) — NOT `pip install databricks-cli` (installs the legacy CLI, no `bundle` subcommands) | ≥ 0.200 | `databricks --version` |
| `dbt-databricks` | `pip install dbt-databricks` (own venv, not the `uv`-managed project venv — dbt has an independent, heavier dependency tree) | ≥ 1.7 | `dbt --version` |

**Primary Dependencies**: Declared in `pyproject.toml` — `[project.dependencies]` (core: `pyyaml`, `lxml`, `databricks-sdk`), `[project.optional-dependencies]` `synthetic` (`faker`, `jinja2`, `xmlschema`) and `dev` (`pytest`, `ruff`, plus `synthetic` via self-reference). One file, resolved and locked by `uv`; no per-directory `requirements.txt` files.
- `databricks-sdk` — Databricks SDK for Python (pipeline tasks, alert APIs)
- Lakeflow / Spark Declarative Pipelines — ingestion framework (built into Databricks runtime)
- `dbt-databricks` ≥ 1.7 — transformation layer
- `Faker` + `Jinja2` — synthetic CAMT.053 generator
- `xmlschema` — XSD validation of generated and ingested files
- `pyyaml` — source contract parsing in parser
- `dbt-labs/dbt_utils` ≥ 1.0 — `date_spine` macro for `dim_date` generation; declared in `dbt/packages.yml`
- Databricks Asset Bundles CLI ≥ 0.200 — IaC deploy

**Storage**:
- Databricks Volume (Unity Catalog managed) — ingestion drop zone for CAMT.053 files (`{catalog}.ingestion.camt053`)
- Databricks Volume (Unity Catalog managed) — Auto Loader schema checkpoint (`cloudFiles.schemaLocation`) for `raw_camt053` (`{catalog}.ingestion.autoloader_checkpoint`); public DBFS root is disabled on UC-enabled workspaces so a dedicated Volume is required
- Delta Lake tables in Unity Catalog — all pipeline outputs (bronze, silver, gold)

**Testing**:
- `pytest` — parser unit tests, synthetic generator tests, contract validation
- `dbt test` — silver/gold model tests (unique, not_null, relationships, accepted_values, custom assertions)
- GitHub Actions CI — XSD validation, dbt compile, dbt test, bundle validate

**Target Platform**: Databricks Free Edition (cloud); Unity Catalog enabled workspace

**Project Type**: Data pipeline / cloud data platform

**Performance Goals**: SC-011 — file drop to dashboard visibility under 5 minutes under normal operating conditions. Latency budget: file_arrival trigger latency (~0–5 s) + Lakeflow run (~1–2 min typical, ~3–5 min cold-start on serverless) + dbt SQL Warehouse run (~1 min). SC-011 is comfortably achievable on a warm serverless pipeline; cold-start on Free Edition serverless may reach 5–7 min. SC-011 is a best-effort target: the pipeline is designed to minimise latency and the spirit of the requirement ("minutes, not hours") is satisfied. Document this caveat in the README and ADR-001.

**Constraints**:
- All compute on Databricks Free Edition (Job Compute clusters; no All-Purpose Compute for Lakeflow)
- No external infrastructure beyond GitHub (for CI)
- No secret values in git; repo references scope/key names only
- Stranger-runnable: zero maintainer secrets required to run the demo

**Scale/Scope**: Single operator; ~12–24 months of monthly ABN AMRO bank exports; estimated 5,000–50,000 transactions total in MVP-1. Databricks Free Edition compute limits apply.

---

## Constitution Check

*GATE: Must pass before implementation. Re-verified after Phase 1 design.*

| # | Principle | Status | Notes |
|---|-----------|--------|-------|
| I | Dual Mandate | **PASS** | Pipeline serves personal finance utility and DE portfolio showcase equally. |
| II | Data Privacy / Public-Private Split | **PASS** | Secrets tiered by context; no values in git; synthetic data only; `counterparty_iban` tagged `pii_category: account_number`; `.gitignore` covers `.env` and auth caches. |
| III | Reproducible by Strangers | **PASS** | Committed synthetic demo dataset; Free Edition only; bring-your-own secrets; no maintainer credentials required. |
| IV | Single Operator, Owner-as-Data | **PASS** | No auth layer; no multi-user UX; `dim_owner`/`bridge_account_owner` deferred to MVP-2; no named-relationship domain entities. |
| V | All-on-Platform, Coherently | **PASS** | All data components on Databricks. GitHub Actions is a standard CI complement; does not constitute "external infra." UC lineage/tags/docs reused, not rebuilt. `dbt-labs/dbt_utils` is a standard dbt-native package (executes on SQL Warehouse); not external infrastructure. |
| VI | Metadata-Driven | **PASS** | Category rules in dbt seed (CSV); every model/column carries description + `meta:` from model #1 (dbt contract enforced). |
| VII | Contracts, Idempotency & Schema Evolution | **PASS** | MERGE on `transaction_natural_key`; checked-in `abn_amro_camt053_v1.0.yaml`; `dbt contract: enforced: true` on all `models/` (silver + gold); **not** applied to `snapshots/` (dbt limitation — snapshots inherit types from source). Breaking change = major version bump + ADR-002 procedure. |
| VIII | DQ at Every Layer | **PARTIAL** | Lakeflow expectations (bronze) + dbt tests (silver/gold) implemented. Elementary deferred to MVP-2. See Complexity Tracking. Post-review additions: `assert_fact_transaction_100pct_coverage` assertion SQL defined (data-model.md §5); schema version drift detection via `assert_schema_version_known` dbt test on `canonical_transaction.source_schema_version`. |
| IX | Environment Separation & UC Governance | **PASS** | `dev_personal_finance` + `prod_personal_finance` UC catalogs; DAB dev/prod targets; no staging; UC sensitivity tags and `pii_category` configured. |
| X | Documentation & Spec-Driven Development | **PASS** | ADR-001/002/003; README with setup guide + spec-kit showcase section; `.specify/` preserved in repo. |
| XI | Internationalization Defaults | **PASS** | MVP-1 is EUR-only (no non-EUR ABN AMRO personal accounts); `amount_eur`/`fx_rate` deferred as additive columns. Locale override (`,` decimal, `YYYY-MM-DD`) respected by parser and generator. |
| XII | Kimball Dimensional Modelling | **PASS** | `fact_transaction` + `dim_account` + `dim_date` + `dim_category` star schema in gold layer. |
| XIII | Scoped to Purpose | **PASS** | Strict tracer-bullet scope; no speculative generality; out-of-scope list explicit. |

---

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| **VIII: Elementary deferred to MVP-2** | Elementary's anomaly detection baselines require multiple pipeline runs of real data. Deploying in MVP-1 produces no actionable signal — only empty monitoring dashboards. | dbt tests provide primary DQ coverage for MVP-1. Elementary will be wired up in MVP-2 as the first action on a live pipeline, when it has run history to learn from. Deferred in design.md §3 MVP-2 scope with the same rationale. |

---

## Project Structure

### Documentation (this feature)

```text
specs/001-mvp1-finance-pipeline/
├── spec.md
├── plan.md              ← this file
├── research.md          ← Phase 0 output
├── data-model.md        ← Phase 1 output (exhaustive typed schema + XPath mappings)
├── quickstart.md        ← Phase 1 output (runnable validation scenarios)
├── checklists/
│   └── requirements.md
└── tasks.md             ← Phase 2 output (/speckit-tasks — not yet created)
```

> **Contract location**: `contracts/abn_amro_camt053_v1.0.yaml` lives at the **repo root** (see Source Code section below), not under `specs/`. The repo-root path is the authoritative runtime location referenced by the parser and CI.

### Source Code (repository root)

```text
pipeline/                           # Lakeflow pipeline + parsers
├── pipeline.py                     # Lakeflow declarative pipeline definition
├── parsers/
│   ├── base.py                     # AbstractParser interface
│   └── abn_amro/
│       └── camt053.py              # ABN AMRO CAMT.053 parser
└── utils/
    ├── file_error_store.py         # File-level error logging
    └── dedup.py                    # source_row_hash computation (SHA-256)

contracts/                          # Checked-in source contracts
└── abn_amro_camt053_v1.0.yaml

dbt/                                # dbt project
├── dbt_project.yml
├── profiles.yml.example
├── packages.yml
├── models/
│   ├── staging/
│   │   ├── stg_canonical_transaction.sql
│   │   └── stg_canonical_transaction.yml
│   ├── silver/
│   │   ├── dim_account.sql + .yml
│   │   ├── dim_date.sql + .yml
│   │   └── dim_category.sql + .yml
│   └── gold/
│       └── fact_transaction.sql + .yml
├── seeds/
│   └── category_rules.csv
├── snapshots/
│   └── dim_categorization_rule.sql
├── macros/
│   └── assert_rescued_data_empty.sql
└── tests/
    └── assert_fact_transaction_100pct_coverage.sql

databricks/                         # Databricks Asset Bundle resources (bundle root config lives at repo root — see below)
├── resources/
│   ├── pipeline.yml                # Lakeflow pipeline (TRIGGERED mode)
│   ├── workflow.yml                # Workflow with file_arrival trigger on Volume path
│   └── dashboard.yml              # AI/BI Dashboard (Lakeview YAML)
└── targets/
    ├── dev.yml
    └── prod.yml

data/
├── synthetic/
│   ├── generator.py
│   ├── templates/
│   │   └── camt053.xml.j2
│   ├── sample/
│   │   └── demo_*.xml              # ~18-24 months, NL persona, EUR-only
│   └── README.md
└── schemas/
    └── camt.053.001.02.xsd

docs/
└── adr/
    ├── ADR-001-architecture.md     # Mermaid diagram lives here
    ├── ADR-002-schema-evolution.md
    └── ADR-003-secrets-management.md

.github/
└── workflows/
    ├── ci.yml
    └── deploy.yml

README.md
databricks.yml                      # DAB bundle root config — MUST live at repo root (CLI only
                                     # searches cwd + ancestors for it, never subdirectories);
                                     # includes databricks/resources/*.yml, databricks/targets/*.yml
pyproject.toml                      # single dependency source of truth (uv-managed)
uv.lock
.python-version                     # 3.11 — pins local `uv` interpreter selection
.env.example
.gitignore
```

**Structure Decision**: Single-project layout with top-level separation by concern. No monorepo sub-packages at MVP-1 scale. All components share one git root and are co-deployed by the Asset Bundle.

---

## Mermaid Architecture Diagram

*(Also appears in ADR-001.)*

```mermaid
flowchart LR
    subgraph Operator
        A[Bank export\nCAMT.053 XML]
    end

    subgraph Databricks Volume
        B[/ingestion/camt053/]
    end

    subgraph Lakeflow Pipeline — TRIGGERED
        C[Auto Loader\nbinaryFile format\none row per file]
        D[bronze.raw_camt053\nappend-only]
        E[ABN AMRO Parser\n+ contract validation\nabn_amro_camt053_v1.0]
        F[bronze.canonical_transaction\nappend; dedup via Auto Loader checkpoint]
        G[bronze.quarantine_transaction\nDQ failures]
        H[bronze.file_error_log\nparse errors + alert]
    end

    subgraph dbt — Kimball Star
        I[silver.stg_canonical_transaction\nsigned amount]
        J[silver.dim_account SCD1]
        K[silver.dim_date calendar]
        L[silver.dim_category\nrules seed]
        M[gold.fact_transaction\ncategory REGEXP JOIN]
    end

    subgraph Serving
        N[AI/BI Dashboard\nSpending by category × time]
    end

    subgraph CI/CD
        O[GitHub Actions CI\nXSD + dbt compile + test]
        P[DAB deploy\ndev or prod]
    end

    A -->|manual upload| B
    B -->|file_arrival trigger| C
    C --> D
    D --> E
    E -->|valid| F
    E -->|DQ fail| G
    E -->|parse error| H
    F --> I
    I --> J & K & L & M
    M --> N
    O -.->|gate| P
    P -.->|deploys| F
    P -.->|deploys| M
    P -.->|deploys| N
```

---

## Key Implementation Decisions

See [research.md](research.md) for full rationale.

| Decision | Choice |
|----------|--------|
| Pipeline trigger | Lakeflow TRIGGERED + Databricks Workflow with `file_arrival` trigger on Volume path (`min_time_between_triggers_seconds: 60`); Workflow task DAG: `task-ingest` (pipeline_task → Lakeflow) → `task-transform` (dbt_task → `dbt run --select staging.* silver.* gold.*`, depends_on task-ingest) |
| CI auth | OAuth M2M service principal; PAT fallback (verify on Free Edition — R-002) |
| Category assignment | dbt seed (category_rules.csv) + REGEXP_LIKE SQL at transform time (retroactive) |
| dbt adapter | dbt-databricks; SQL Starter Warehouse; UC three-level namespace |
| Dashboard-as-code | Lakeview YAML in DAB resources/ |
| Source row hash | SHA-256(`file_name | statement_id | ntry_ref | tx_idx_in_entry`) |
| Error surfaces | `file_error_log` (file-level) + `quarantine_transaction` (record-level) |
| Upload mechanism | REST Files API (`PUT /api/2.0/fs/files/`) via `curl` in `make upload` — `databricks fs cp` CLI bug: empty UC volumes return HTTP 404 on the pre-write directory check, aborting with "Bad Request". REST API writes unconditionally with no prior directory check. Auth: `databricks auth token --output json \| python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])"`. `DATABRICKS_HOST` from `.env` via `include .env; export`. |
| Struct field cast `.alias()` | All `.cast()` calls on struct field projections (`_tx.field`) in `_all_canonical_candidates` require an explicit `.alias("field_name")`. Without it, Spark does not reliably preserve the column name after casting a struct field access, causing downstream SQL expressions in `@dlt.expect_or_drop` and `.filter()` to fail at runtime with "column cannot be resolved". Affects `tx_idx_in_entry`, `amount`, `reversal_indicator` — any cast struct field that is referenced by name downstream. |
| DAB variable wiring | Two-tier split: **static per-env config** (`catalog`, `prefix`, `volume_path`, `checkpoint_path`) is committed in `targets/dev.yml` / `targets/prod.yml`; **secrets and user-specific IDs** (`warehouse_id`, `operator_email`) are injected via `BUNDLE_VAR_<varname>` env vars and MUST NOT appear in committed files. Local deploy: `set -a && source .env && set +a && databricks bundle deploy --target <env>` (run from the repo root — `databricks.yml` lives there, not in a `databricks/` subdirectory). CI deploy: `BUNDLE_VAR_warehouse_id` and `BUNDLE_VAR_operator_email` set from GitHub Actions secrets (`DATABRICKS_WAREHOUSE_ID`, `OPERATOR_EMAIL`). Neither variable has a default in `databricks.yml` — `bundle validate` fails if unset (FR-021). |
| Dependency management | Single `pyproject.toml` (`uv`-managed) replaces the three previously-drifting sources: `pipeline/requirements.txt` and `data/synthetic/requirements.txt` (both removed) and CI's inline `pip install`. `requires-python = ">=3.11"` plus a committed `.python-version` pin `uv`'s interpreter selection — local `uv run` was silently falling back to a stray Python 3.10 install with no `requires-python` set, which is how the `datetime.UTC` (3.11+) regression from the checkpoint-path fix went undetected locally despite CI (which pinned 3.11 via `actions/setup-python`) passing. CI now uses `astral-sh/setup-uv@v5` + `uv sync --extra dev` instead of hand-maintained `pip install` lists. |

---

## Phase Outputs

| Artifact | Status | Path |
|----------|--------|------|
| research.md | ✅ Complete | `specs/001-mvp1-finance-pipeline/research.md` |
| data-model.md | ✅ Complete | `specs/001-mvp1-finance-pipeline/data-model.md` |
| contracts/abn_amro_camt053_v1.0.yaml | ✅ Complete | `contracts/` (repo root — authoritative runtime location) |
| quickstart.md | ✅ Complete | `specs/001-mvp1-finance-pipeline/quickstart.md` |
| tasks.md | ✅ Complete | `specs/001-mvp1-finance-pipeline/tasks.md` |

---

## Out of Scope for MVP-1

Do not implement: `dim_owner` / `bridge_account_owner`; `fact_account_balance_snapshot` + Option-C balance cross-check; Elementary; fault-injection fixtures; manual reclassification UI; ADR-004 (MDDE strategy); `docs/instructions/` stubs; multi-currency fields (`amount_eur`, `fx_rate`); MCP server; Streamlit simulation; FI/RE metrics.
