# Tasks: MVP-1 End-to-End Finance Pipeline

**Feature**: 001-mvp1-finance-pipeline | **Branch**: `001-mvp1-finance-pipeline`
**Input**: Design documents from `specs/001-mvp1-finance-pipeline/`
**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md) | **Data Model**: [data-model.md](data-model.md)

Tests are included because `pytest` unit tests and contract validation are explicitly listed in plan.md Technical Dependencies, and SC-009/SC-010 require a committed test suite verifying synthetic data and quarantine routing.

## Format: `[ID] [P?] [Story?] Description`

- **[P]**: Parallelizable within the same phase (different files, no intra-phase dependency)
- **[Story]**: User story label (US1–US5); omitted for Setup, Foundational, and Polish phases
- All tasks specify exact file paths

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repository scaffolding, tooling config, raw dependencies

- [x] T001 Create all top-level directories per plan.md: `pipeline/parsers/abn_amro/`, `pipeline/utils/`, `dbt/models/staging/`, `dbt/models/silver/`, `dbt/models/gold/`, `dbt/seeds/`, `dbt/snapshots/`, `dbt/macros/`, `dbt/tests/`, `databricks/resources/`, `databricks/targets/`, `data/synthetic/templates/`, `data/synthetic/sample/`, `data/schemas/`, `docs/adr/`, `.github/workflows/`, `tests/unit/`, `tests/fixtures/`
- [x] T002 [P] Create `.gitignore` covering: `.env`, `databricks-cli-*`, `*.cfg` (Databricks auth cache), `dbt/target/`, `dbt/logs/`, `dbt/.user.yml`, `__pycache__/`, `*.pyc`, `*.egg-info/`, `.pytest_cache/`, `.ruff_cache/`
- [x] T003 [P] Create `.env.example` documenting all required variable names with placeholder values and inline comments: `DATABRICKS_HOST`, `DATABRICKS_WAREHOUSE_ID_DEV`, `DATABRICKS_WAREHOUSE_ID_PROD`, `DBT_TOKEN`, `DATABRICKS_CLIENT_ID`, `DATABRICKS_CLIENT_SECRET` *(Note: superseded by T065 — `DATABRICKS_WAREHOUSE_ID_DEV`/`_PROD` removed; `dbt/profiles.yml.example` now reads `BUNDLE_VAR_warehouse_id` directly, so one variable serves both the bundle deploy and local `dbt run`.)*
- [x] T004 [P] Download `camt.053.001.02.xsd` (ISO 20022 CAMT.053 schema) to `data/schemas/camt.053.001.02.xsd`; verify the XSD is well-formed by running `python -c "import xmlschema; xmlschema.XMLSchema('data/schemas/camt.053.001.02.xsd')"`
- [x] T005 [P] Create `pipeline/requirements.txt` with pinned versions: `xmlschema>=2.0,<3`, `pyyaml>=6.0`, `databricks-sdk>=0.20`; create `data/synthetic/requirements.txt` with `faker>=24.0`, `jinja2>=3.1`, `xmlschema>=2.0,<3`; create `pyproject.toml` with `[tool.pytest.ini_options]` setting `testpaths = ["tests"]`, `python_files = ["test_*.py"]` *(Note: superseded by T064 — both `requirements.txt` files were removed and their contents folded into `pyproject.toml` `[project.dependencies]` / `[project.optional-dependencies]` as the single dependency source of truth.)*

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core interfaces and project scaffolding that ALL user stories depend on

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [x] T006 Create all Python package `__init__.py` files: `pipeline/__init__.py`, `pipeline/parsers/__init__.py`, `pipeline/parsers/abn_amro/__init__.py`, `pipeline/utils/__init__.py`, `tests/__init__.py`, `tests/unit/__init__.py`, `tests/fixtures/__init__.py`
- [x] T007 [P] Create `pipeline/parsers/base.py` defining `AbstractParser` ABC with abstract methods: `parse(xml_content: str, file_name: str) -> list[dict]`, `validate_contract(contract_path: str, xml_content: str) -> None` (raises on violation), `get_contract_version() -> str`, `get_bank() -> str`; define `FileParseError(Exception)` in same file
- [x] T008 [P] Create `dbt/dbt_project.yml`: project name `personal_finance`, model paths with `+catalog` set via variable for UC three-level namespace, `staging/` materialized as views, `silver/` as incremental, `gold/` as incremental; `+contract: {enforced: true}` on silver and gold; seeds path `seeds/`, snapshots path `snapshots/`; create `dbt/packages.yml` with `dbt-labs/dbt_utils [">=1.0.0","<2.0.0"]`; create `dbt/profiles.yml.example` with `dev` target (`catalog: dev_personal_finance`) and `prod` target (`catalog: prod_personal_finance`), both using `type: databricks`, `http_path: "{{ env_var('DATABRICKS_HTTP_PATH') }}"`, `token: "{{ env_var('DBT_TOKEN') }}"`
- [x] T009 [P] Create `dbt/seeds/category_rules.csv` with columns `category_name,pattern,priority` and initial rules: Groceries (`(?i)(albert.heijn|jumbo|lidl|aldi|plus\b|dirk)`, 10), Transport (`(?i)(ns\.nl|ov-chipkaart|gvb|ret|htm|arriva|connexxion)`, 20), Dining (`(?i)(thuisbezorgd|uber.eats|deliveroo|cafe\b|restaurant|mcdonalds|kfc|subway)`, 30), Utilities (`(?i)(vattenfall|nuon|eneco|essent|ziggo|kpn|odido|vodafone|t-mobile)`, 40), Healthcare (`(?i)(apotheek|zorgverzekering|kruidvat|etos|drogist|cgm|huisarts)`, 50), Entertainment (`(?i)(netflix|spotify|youtube.premium|cinema|bioscoop|pathe|ticketmaster)`, 60), Household (`(?i)(ikea|action\b|hema|praxis|gamma\b|intratuin|karwei)`, 70), Salary (`(?i)(salaris|loon|payroll|betaald.+door)`, 80), Uncategorized (`.`, 999)
- [x] T010 Create `databricks/databricks.yml`: bundle name `personal-finance`; workspace `host: ${var.databricks_host}`; variables: `databricks_host`, `catalog`, `volume_path`, `checkpoint_path`, `prefix`; `include: [resources/pipeline.yml, resources/workflow.yml, resources/dashboard.yml]`; `sync.exclude: [specs/, .specify/, .claude/, data/synthetic/sample/, tests/]` *(Note: `databricks_host` variable and `workspace: host: ${var.databricks_host}` were not implemented — workspace host is resolved from CLI auth (`databricks auth login`), not a DAB variable. Also, `dashboard.yml` is commented out of `include:` in the committed file, pending UI export per R-005. T011 also references `databricks_host` in target vars — equally invalid. Superseded by T066 — `databricks.yml` was moved from `databricks/databricks.yml` to the repo root; see INC-004 in `docs/ai-incidents.md`.)*
- [x] T011 [P] Create `databricks/targets/dev.yml`: target `dev`, variables `catalog: dev_personal_finance`, `prefix: dev`, `volume_path: /Volumes/dev_personal_finance/ingestion/camt053/`, `checkpoint_path: /Volumes/dev_personal_finance/ingestion/autoloader_checkpoint/`; create `databricks/targets/prod.yml`: same structure with `prod_personal_finance`, prefix `prod`, prod Volume and checkpoint paths. *(Note: original `dbfs:/autoloader/…` paths corrected to UC Volume paths — public DBFS root is disabled on UC-enabled workspaces.)*

**Checkpoint**: Foundation ready — interfaces, dbt scaffolding, and DAB skeleton in place

---

## Phase 3: User Story 1 — Ingest and View Categorized Spending (P1) 🎯 MVP

**Goal**: Drop a CAMT.053 file → pipeline auto-processes → categorized spending visible on dashboard

**Independent Test**: Upload `data/synthetic/sample/demo_2024_01.xml` to the dev ingestion Volume; within 5 minutes (SC-011), verify `gold.fact_transaction` row count matches `bronze.canonical_transaction` row count and the dashboard shows spending by category with correct amounts.

### Lakeflow Pipeline & Parser

- [x] T012 [P] [US1] Implement `pipeline/utils/dedup.py`: `compute_source_row_hash(file_name: str, statement_id: str, ntry_ref: str | None, tx_idx_in_entry: int) -> str` using `hashlib.sha256("|".join([file_name, statement_id, ntry_ref or "", str(tx_idx_in_entry)]).encode()).hexdigest()`; `compute_transaction_natural_key(account_iban, booking_date, amount, credit_debit_indicator, ntry_ref, end_to_end_id) -> str` using the same approach with the six cross-file dedup fields per data-model.md §3.1
- [x] T013 [P] [US1] Implement `pipeline/utils/file_error_store.py`: `log_file_error(spark, catalog: str, schema: str, file_name: str, file_path: str, error_reason: str, pipeline_run_id: str) -> None`; creates `{catalog}.{schema}.file_error_log` (DDL: `file_name STRING, file_path STRING, error_reason STRING, error_timestamp TIMESTAMP, pipeline_run_id STRING`) if not exists, then appends one row via `spark.createDataFrame([...]).write.mode("append")`
- [x] T014 [US1] Implement `pipeline/parsers/abn_amro/camt053.py`: class `AbnAmroCamt053Parser(AbstractParser)`; `parse(xml_content, file_name)` — parse XML root, extract namespace URI as `source_schema_version`, iterate `BkToCstmrStmt/Stmt/Ntry`, for each `NtryDtls/TxDtls` element build a dict with all canonical_transaction columns per data-model.md §1.2 (statement fields, account fields, core transaction fields, counterparty with DBIT/CRDT direction logic, description fields), compute `source_row_hash` via `dedup.py`, set constants `source_bank='abn_amro'`, `source_format='camt053'`, `source_contract_version='abn_amro_camt053_v1.0'`, raise `FileParseError` on XML parse failure; `validate_contract(contract_path, xml_content)` — load YAML, check each `required: true` field's XPath exists and is non-empty in the parsed XML, check `allowed_values` constraints; `get_contract_version()` returns `'abn_amro_camt053_v1.0'`; `get_bank()` returns `'abn_amro'`
- [x] T015 [US1] Implement `pipeline/pipeline.py`: Lakeflow Spark Declarative Pipeline — (1) `@dlt.table("raw_camt053")` using `spark.readStream.format("cloudFiles").option("cloudFiles.format","binaryFile")` reading from Volume path, casting `content` BINARY to STRING as `_raw_xml`, selecting `_metadata.file_name` as `source_file_name`, `_metadata.file_path` as `source_file_path`, `_metadata.file_modification_time`, `current_timestamp()` as `ingested_at`; (2) `@dlt.table("canonical_transaction")` — for each row in raw_camt053, instantiate `AbnAmroCamt053Parser`, call `validate_contract` then `parse`; on `FileParseError` call `log_file_error` and continue; explode parsed rows into a DataFrame, apply `@dlt.expect_or_drop` expectations: `booking_date_not_null` (`booking_date IS NOT NULL`), `amount_positive` (`amount > 0`), `valid_credit_debit_indicator` (`credit_debit_indicator IN ('CRDT','DBIT')`), `account_iban_not_null` (`account_iban IS NOT NULL`), `source_row_hash_not_null` (`source_row_hash IS NOT NULL`); dropped rows go to `quarantine_transaction` via `@dlt.expect_or_drop`; write to `canonical_transaction` with MERGE on `source_row_hash` *(Note: "MERGE on `source_row_hash`" was not implemented — the actual pipeline uses DLT append-based streaming; there is no explicit MERGE. DLT handles incremental processing via Auto Loader's file checkpoint. The pipeline was also restructured into multiple intermediate tables — `_parsed_camt053`, `_all_canonical_candidates`, `file_error_log`, `quarantine_transaction` — rather than a single `canonical_transaction` function. Also, `log_file_error` from `file_error_store.py` (T013) was not used; `file_error_log` is a DLT table defined directly in `pipeline.py`.)*

### dbt Silver / Gold Models

- [x] T016 [P] [US1] Create `dbt/models/staging/stg_canonical_transaction.sql`: SELECT all columns from `{{ source('bronze', 'canonical_transaction') }}`, add `CASE WHEN credit_debit_indicator = 'CRDT' THEN amount ELSE -amount END AS signed_amount`, WHERE `status = 'BOOK'`; create `dbt/models/staging/stg_canonical_transaction.yml`: model description, source declaration for `bronze.canonical_transaction`, all column descriptions with `meta: {stereotype}`, `contract: {enforced: true}`, dbt test `accepted_values` on `credit_debit_indicator`
- [x] T017 [P] [US1] Create `dbt/models/silver/dim_account.sql`: incremental MERGE on `account_iban`, `MD5(account_iban) AS account_sk`, `CASE WHEN servicer_bic = 'ABNANL2A' THEN 'ABN AMRO' ELSE servicer_bic END AS bank_name`, `COALESCE(account_type_override, 'current') AS account_type`, `MIN(booking_date) AS first_seen_date`, `MAX(booking_date) AS last_seen_date`, `current_timestamp() AS dbt_updated_at`; create `dbt/models/silver/dim_account.yml`: all column descriptions, `meta: {domain, layer: silver, stereotype: dimension, grain, sensitivity, update_strategy: merge}` per data-model.md §2.2, dbt tests: unique + not_null on `account_iban`, `contract: {enforced: true}`
- [x] T018 [P] [US1] Create `dbt/models/silver/dim_date.sql`: uses `{{ dbt_utils.date_spine(datepart="day", start_date="cast('2017-01-01' as date)", end_date="cast('2031-01-01' as date)") }}`, derives all calendar columns per data-model.md §2.3 (remap Spark `DAYOFWEEK` from Sun=1 to ISO Mon=1 via `CASE`), materialized as `table`; create `dbt/models/silver/dim_date.yml`: all column descriptions with `meta: {stereotype}` per data-model.md §2.3, dbt tests: unique + not_null on `date_sk`
- [x] T019 [P] [US1] Create `dbt/models/silver/dim_category.sql`: SELECT distinct `category_name`, `MD5(category_name) AS category_sk`, `ROW_NUMBER() OVER (ORDER BY priority) AS sort_order`, `TRUE AS is_active`, `current_timestamp() AS dbt_updated_at` FROM `{{ ref('category_rules') }}`; ensure `'Uncategorized'` row exists (UNION if not present in seed); create `dbt/models/silver/dim_category.yml`: all column descriptions with `meta:` per data-model.md §2.4, dbt tests: unique + not_null on `category_name`, `contract: {enforced: true}`
- [x] T020 [US1] Create `dbt/models/gold/fact_transaction.sql`: full SQL per data-model.md §3.1 — (1) dedup CTE using `ROW_NUMBER() OVER (PARTITION BY account_iban, booking_date, amount, credit_debit_indicator, COALESCE(transaction_ref,''), COALESCE(end_to_end_id,'') ORDER BY ingested_at ASC) AS file_rank`, (2) `transaction_natural_key = SHA2(CONCAT_WS('|', account_iban, CAST(booking_date AS STRING), CAST(amount AS STRING), credit_debit_indicator, COALESCE(transaction_ref,''), COALESCE(end_to_end_id,'')), 256)`, (3) ranked_rules CTE using CROSS JOIN `{{ ref('category_rules') }}` with REGEXP_LIKE on description + remittance_unstructured + ROW_NUMBER by priority, (4) final SELECT with `COALESCE(category_name, 'Uncategorized')`, FK joins to dim_account/dim_date/dim_category, `is_categorized = (category_name != 'Uncategorized')`, `MD5(transaction_natural_key) AS transaction_sk`, `current_timestamp() AS dbt_updated_at`; WHERE `file_rank = 1`; create `dbt/models/gold/fact_transaction.yml`: all column descriptions, `meta: {stereotype, grain: one row per unique real-world transaction deduplicated by transaction_natural_key, sensitivity: sensitive, pii_category: account_number}` on `counterparty_iban` per data-model.md §3.1 and §4, dbt tests: unique + not_null on `transaction_natural_key`, not_null on `category_sk`/`account_sk`/`date_sk`/`booking_date`/`amount`, relationships to `dim_account.account_sk`/`dim_date.date_sk`/`dim_category.category_sk`, accepted_values on `credit_debit_indicator`; `contract: {enforced: true}`
- [x] T021 [P] [US1] Create `dbt/snapshots/dim_categorization_rule.sql`: dbt snapshot on `{{ ref('category_rules') }}` with `strategy='check'`, `unique_key='category_name'`, `check_cols=['pattern','priority']`, `target_schema='silver'`; captures category rule change history for "why did my category spend change?" auditability
- [x] T022 [P] [US1] Create `dbt/models/staging/sources.yml`: declare `bronze` source schema with tables `canonical_transaction`, `quarantine_transaction`, `raw_camt053` — required by `stg_canonical_transaction.sql`, `assert_fact_transaction_100pct_coverage.sql`, and the `assert_rescued_data_empty` macro

### DAB Pipeline & Workflow Resources

- [x] T023 [US1] Create `databricks/resources/pipeline.yml`: Lakeflow pipeline resource named `${var.prefix}-personal-finance-ingest`, type `pipeline`, TRIGGERED mode (`continuous: false`), `libraries: [{file: {path: pipeline/pipeline.py}}]`, UC catalog `${var.catalog}`, target schema `bronze`, storage configuration for Auto Loader checkpoint path `${var.checkpoint_path}`, clusters: single-node Job Compute (no All-Purpose per R-001), photon disabled (Free Edition constraint)
- [x] T024 [US1] ~~Create `databricks/resources/workflow.yml` with 5-minute cron schedule (`0/5 * * * ?`)~~ **(superseded by T054 — replaced with `file_arrival` trigger)**
- [x] T025 [US1] Create `databricks/resources/dashboard.yml`: Lakeview YAML AI/BI Dashboard named `${var.prefix}-Personal Finance`; datasets: `fact_transaction` from `${var.catalog}.gold.fact_transaction`, `dim_category` from `${var.catalog}.silver.dim_category`, `dim_date` from `${var.catalog}.silver.dim_date`; pages: (1) Spending by Category — bar chart of `category_name × SUM(ABS(signed_amount))` filtered to `credit_debit_indicator = 'DBIT'`; (2) Monthly Trend — line chart of `year_month × total_spend`; time-period filter control (month/quarter selector); note in comments that initial YAML should be exported from UI per R-005 then committed

### Parser Unit Tests

- [x] T026 [P] [US1] Create `tests/unit/test_camt053_parser.py`: pytest tests using `tests/fixtures/valid_camt053_single_entry.xml` (created in T033): (1) valid parse → booking_date is `datetime.date`, amount is `Decimal`, credit_debit_indicator is `'DBIT'`, account_iban is non-null; (2) source_row_hash is stable across two parse calls with identical input; (3) null ntry_ref does not produce identical hash for tx_idx 0 vs 1 (COALESCE guard); (4) parser raises `FileParseError` on non-XML input; (5) namespace URI extracted correctly from root element; (6) validate_contract raises on a file missing required `Stmt/Acct/Id/IBAN` field

**Checkpoint**: US1 complete. Run `databricks bundle deploy --target dev`, upload demo file, confirm dashboard shows categorized spending within 5 minutes.

---

## Phase 4: User Story 2 — Reproduce the Pipeline from Scratch (P2)

**Goal**: A fresh clone + synthetic data + README → pipeline runs end-to-end with no maintainer credentials

**Independent Test**: Clone repo into a fresh workspace, follow README steps using `data/synthetic/sample/`, run pipeline — dashboard shows correct spending totals matching documented expected values; no maintainer credentials required.

- [x] T027 [P] [US2] Create `data/synthetic/templates/camt053.xml.j2`: Jinja2 template for CAMT.053 XML matching `camt.053.001.02.xsd` and namespace `urn:iso:std:iso:20022:tech:xsd:camt.053.001.02`; template parameters: `statement_id`, `account_iban`, `account_name`, `servicer_bic`, `currency` (hardcoded EUR), and a list `entries` where each entry has `booking_date`, `value_date`, `amount`, `credit_debit_indicator`, `ntry_ref`, `status` (BOOK), `counterparty_name`, `counterparty_iban`, `description`, `remittance_unstructured`, `bank_transaction_code`; include all required CAMT.053 wrapping elements (`BkToCstmrStmt`, `GrpHdr`, `Stmt`, `Ntry`, `NtryDtls`, `TxDtls`)
- [x] T028 [US2] Implement `data/synthetic/generator.py`: CLI with argparse flags `--seed INT` (default 42), `--months INT` (default 18), `--output PATH` (default `data/synthetic/sample/`), `--inject-invalid INT` (default 0); uses `Faker('nl_NL')` seeded with `--seed` for deterministic NL persona (IBAN format `NL__ABNA__________`, Dutch merchant names); generates one CAMT.053 file per month named `demo_YYYY_MM.xml`; normal transactions per month: 3–8 grocery debits, 1–3 transport debits, 1–2 dining debits, 2 utility debits, 1 salary credit (CRDT), 0–2 misc debits; `--inject-invalid N` appends N entries with either `booking_date` omitted or `amount` set to 0; validate every output file against `data/schemas/camt.053.001.02.xsd` before writing; print record count per file to stdout; exit 0 on success, 1 on XSD validation failure
- [x] T029 [US2] Generate and commit the demo dataset: run `python data/synthetic/generator.py --seed 42 --months 20 --output data/synthetic/sample/` producing `demo_2024_01.xml` through `demo_2025_08.xml` (~20 files, ~180–280 transactions total); verify XSD validation passes for all files; record expected record counts per file in `data/synthetic/README.md` for regression baseline
- [x] T030 [P] [US2] Create `data/synthetic/README.md`: documents `generator.py` CLI flags and examples, expected output structure, per-file expected record counts for the committed demo dataset (regression baseline table), statement that synthetic data is fully seeded-Faker generated and contains no real financial data per Constitution Principle II
- [x] T031 [P] [US2] Create `tests/unit/test_generator.py`: pytest tests for `data/synthetic/generator.py` — (1) default run (`--seed 42 --months 3`) produces XSD-valid files, count verified with xmlschema; (2) record count per file matches documented expected value for `--seed 42 --months 1`; (3) `--inject-invalid 2` produces exactly 2 entries that violate booking_date NOT NULL or amount > 0; (4) two runs with `--seed 42 --months 3` produce byte-identical files (deterministic); (5) `--output` flag writes to correct directory
- [x] T032 [P] [US2] Create `tests/unit/test_contract_validation.py`: pytest tests — (1) all committed demo files in `data/synthetic/sample/` pass `AbnAmroCamt053Parser.validate_contract('contracts/abn_amro_camt053_v1.0.yaml', xml_content)` with no exception; (2) an XML file with `Stmt/Acct/Id/IBAN` element removed fails contract validation with a descriptive error naming the missing field; (3) an XML file with `account_currency = 'USD'` (violates `allowed_values: [EUR]`) fails with descriptive error
- [x] T033 [P] [US2] Create `tests/fixtures/valid_camt053_single_entry.xml`: minimal valid CAMT.053 XML with one Ntry containing one TxDtls; fill all required fields per `contracts/abn_amro_camt053_v1.0.yaml`; use `NL91ABNA0417164300` as account IBAN, booking_date `2024-01-15`, amount `€42.50`, DBIT, ntry_ref `REF001`, description `Albert Heijn 1234`; used as known-good fixture by T026 and T032
- [x] T034 [US2] Create `README.md`: (1) project overview and dual mandate (personal finance utility + DE portfolio on Databricks Free Edition), (2) prerequisites table (Free Edition workspace, Databricks CLI, dbt-databricks, Python 3.11+, GitHub account for CI), (3) step-by-step setup — clone, create UC catalogs `dev_personal_finance` + `prod_personal_finance`, copy `.env.example` to `.env` and fill, `databricks bundle deploy --target dev`, (4) running the pipeline — `databricks fs cp <file> <Volume>`, monitor in Workflows UI, open dashboard, (5) running synthetic data generator and `pytest tests/unit/`, (6) portfolio showcase section with Mermaid architecture diagram (copy from plan.md), links to ADRs and quickstart.md, (7) SC-011 latency note: "5-minute best-effort target; cold-start on Free Edition Job Compute may reach 7–10 minutes — this is a platform constraint, not a design flaw"

**Checkpoint**: US2 complete. Reviewer can clone repo, follow README, and run end-to-end on a fresh workspace.

---

## Phase 5: User Story 3 — Trust Data Quality (P3)

**Goal**: Every record accounted for — processed or quarantined with reason — with observable alerting

**Independent Test**: Upload `tests/fixtures/dq_test_with_invalid.xml` alongside `data/synthetic/sample/demo_2024_01.xml`; verify valid records from both files appear in `fact_transaction`, exactly 2 records appear in `quarantine_transaction` with `failure_reason` identifying the violated expectation, and `quarantine + fact = total input`.

- [x] T035 [P] [US3] Create `dbt/macros/assert_rescued_data_empty.sql`: dbt generic test macro `{% macro test_assert_rescued_data_empty(model, column_name) %}` that returns `SELECT * FROM {{ model }} WHERE {{ column_name }} IS NOT NULL`; test fails if any row returned (non-null `_rescued_data` means unexpected fields were captured by Auto Loader's schema evolution handler); add this test to `stg_canonical_transaction.yml` on the `_rescued_data` column
- [x] T036 [US3] Add schema drift and rescued-data tests to `dbt/models/staging/stg_canonical_transaction.yml`: (1) `accepted_values` test on `source_schema_version` with `values: ['urn:iso:std:iso:20022:tech:xsd:camt.053.001.02']` and `config: {severity: warn}` (drift is a warning, not a build failure — observable but not blocking); (2) `assert_rescued_data_empty` test on `_rescued_data` column (fail if Auto Loader rescued unexpected fields)
- [x] T037 [P] [US3] Generate and commit `tests/fixtures/dq_test_with_invalid.xml`: run `python data/synthetic/generator.py --seed 999 --months 1 --inject-invalid 2 --output tests/fixtures/`; rename output to `dq_test_with_invalid.xml`; verify it contains ≥8 valid entries and exactly 2 entries with DQ violations (one missing booking_date, one with amount=0); this fixture satisfies SC-010
- [x] T038 [US3] Create `dbt/tests/assert_fact_transaction_100pct_coverage.sql`: implement 100% accounting check from data-model.md §5 — returns `source_row_hash` values from `{{ source('bronze', 'canonical_transaction') }}` that are (a) NOT IN `{{ source('bronze', 'quarantine_transaction') }}` and (b) NOT represented in `{{ ref('fact_transaction') }}` via any canonical row sharing the same `transaction_natural_key`; the NOT EXISTS subquery must recompute natural_key using the same SHA2 formula as `fact_transaction.sql`; test must return 0 rows (any row = untracked data loss); add this test to `dbt/models/gold/fact_transaction.yml` or run as a standalone dbt test
- [x] T039 [US3] Add file_error_log alert step to `databricks/resources/workflow.yml`: add final task `task-check-errors` (depends_on task-transform) that runs a Python notebook or inline Python script querying `SELECT COUNT(*) FROM ${var.catalog}.bronze.file_error_log WHERE error_timestamp >= :run_start` and calling `sys.exit(1)` if count > 0; this causes the Workflow to fail, triggering the `email_notifications.on_failure` configured in T024 as the FR-019 observable alert
- [x] T040 [P] [US3] Create `tests/unit/test_quarantine_routing.py`: pytest tests for DQ expectation routing in `pipeline/pipeline.py` — use a Pandas-backed mini Spark session or mock; (1) a record dict with `booking_date=None` → verify it does NOT appear in canonical rows and DOES appear in quarantine rows with `failure_reason='booking_date_not_null'`; (2) `amount=0` → quarantined; (3) `credit_debit_indicator='XXXX'` → quarantined; (4) all-valid record → passes through to canonical, not quarantined; load XML from `tests/fixtures/valid_camt053_single_entry.xml` and `tests/fixtures/dq_test_with_invalid.xml`

**Checkpoint**: US3 complete. Upload `tests/fixtures/dq_test_with_invalid.xml` to dev Volume, run pipeline, confirm `quarantine_transaction` has 2 rows and `fact_transaction + quarantine = input total`.

---

## Phase 6: User Story 4 — Deploy Safely to Dev and Prod (P4)

**Goal**: Code changes proven in isolated dev before promoting to prod; CI gate enforces quality

**Independent Test**: Deploy to dev and run pipeline; then deploy to prod; confirm `SELECT COUNT(*) FROM prod_personal_finance.gold.fact_transaction` returns 0 (prod untouched by dev run), and `SELECT COUNT(*) FROM dev_personal_finance.gold.fact_transaction` returns > 0.

- [x] T041 [P] [US4] Create `.github/workflows/ci.yml`: GitHub Actions, trigger on `pull_request` to `main`; jobs: (1) `validate` — checkout, install `xmlschema pyyaml`, XSD-validate all `data/synthetic/sample/*.xml` against `data/schemas/camt.053.001.02.xsd`, run contract validation on all demo files; (2) `test` — install `pipeline/requirements.txt`, `pip install pytest`, run `pytest tests/unit/`; (3) `dbt-compile` — `pip install dbt-databricks`, `dbt deps && dbt compile` against a stub dev profile (no live warehouse needed for compile); (4) `bundle-validate` — `pip install databricks-cli`, `databricks bundle validate --target dev` and `--target prod`; auth via `DATABRICKS_HOST` + `DATABRICKS_TOKEN` GitHub Actions secrets (PAT per R-002) *(Note: `pip install databricks-cli` in step (4) was superseded by T055 — use the curl installer: `curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh`, followed by a `databricks --version` assertion. `pip install databricks-cli` installs the old Python CLI which lacks `bundle` commands. Also superseded by T064 — steps (1) and (2) now install via `astral-sh/setup-uv@v5` + `uv sync --extra dev` instead of ad hoc `pip install` lists; `dbt-compile` (3) still uses plain `pip install dbt-databricks` per the Toolchain Registry, deliberately kept out of the `uv`-managed venv.)*
- [x] T042 [US4] Create `.github/workflows/deploy.yml`: trigger `on: push: branches: [main]` → deploy dev; trigger `on: release: types: [published]` → deploy prod; each job runs `databricks bundle deploy --target <env>` after `needs: [ci]` (requires CI workflow to pass); uses same GitHub Actions secrets as CI; add comment referencing ADR-003 for credential rotation instructions *(Note: `on: push: branches: [main]` was not implemented — actual dev deploy trigger is `workflow_run: workflows: ["CI"] types: [completed]` with a condition on `conclusion == 'success'`. This is cross-workflow gating, not `needs:` — `needs:` only works within the same workflow file. T060 added env vars to deploy.yml but did not correct this trigger description.)*
- [x] T043 [P] [US4] Create `scripts/setup_uc.sh`: bash script using `databricks` CLI to create Unity Catalog catalogs `dev_personal_finance` and `prod_personal_finance` (if not existing) with schemas `bronze`, `silver`, `gold` in each; create Unity Catalog Volumes `{catalog}.ingestion.camt053` (file drop zone) and `{catalog}.ingestion.autoloader_checkpoint` (Auto Loader `cloudFiles.schemaLocation`) for both dev and prod; document as one-time setup step in README.md §3 Setup
- [x] T044 [US4] Verify dev/prod isolation end-to-end: following quickstart.md Scenario 10, deploy to prod (`databricks bundle deploy --target prod`), confirm prod catalog has zero fact rows while dev has data; ensure `databricks/targets/dev.yml` and `prod.yml` reference distinct Volume paths and catalog names with no overlap; document the isolation verification as a deployment checklist item in README.md

**Checkpoint**: US4 complete. CI runs on every PR; merge to main deploys dev; GitHub release deploys prod.

---

## Phase 7: User Story 5 — Discover and Understand the Data Model (P5)

**Goal**: Every table and column self-describing in catalog; architecture navigable without reading source code

**Independent Test**: Run `dbt docs generate --target dev` and the Scenario 8 metadata check from quickstart.md; confirm zero missing descriptions. Browse Unity Catalog for any table — all descriptions and `meta:` tags present.

- [x] T045 [P] [US5] Create `docs/adr/ADR-001-architecture.md`: decision record for TRIGGERED Lakeflow + 5-minute Workflow schedule on Free Edition; alternatives rejected (continuous DLT, file-arrival trigger, manual-only per R-001); Mermaid flowchart from plan.md (verbatim copy); SC-011 latency budget breakdown: schedule wait 0–5 min + Lakeflow 1–2 min + dbt 1 min = 5-min best-effort, 7–10 min worst-case on cold Free Edition Job Compute; note this is a platform constraint, not a design flaw, documented here so the portfolio reader understands the trade-off *(Note: the trigger description here is inverted — superseded by T053 and T057. The committed ADR-001 records `file_arrival` trigger as the chosen approach and the 5-minute cron as the rejected alternative. The latency budget no longer includes "schedule wait 0–5 min"; the `file_arrival` trigger fires within seconds. Refer to T053/T057 for the correct ADR-001 content.)*
- [x] T046 [P] [US5] Create `docs/adr/ADR-002-schema-evolution.md`: decision record for contract versioning scheme (minor bump = additive field, major bump = breaking change + ADR); namespace → contract version mapping table (`urn:iso:std:iso:20022:tech:xsd:camt.053.001.02` → `abn_amro_camt053_v1.0`; future `camt.053.001.08` → triggers ADR); change procedure: bump contract YAML version, update parser namespace mapping, update `assert_schema_version_known` accepted_values in `stg_canonical_transaction.yml`, write new ADR; link to `contracts/abn_amro_camt053_v1.0.yaml`
- [x] T047 [P] [US5] Create `docs/adr/ADR-003-secrets-management.md`: tiered secrets strategy — no values in git (scope/key names only); local dev uses `.env` (gitignored, see `.env.example`); CI/CD uses GitHub Actions secrets; OAuth M2M service principal is preferred (modern, non-human credential per R-002); PAT is the verified Free Edition fallback until M2M confirmed available (run `databricks service-principals list` to verify); GitHub Actions secret names: `DATABRICKS_HOST`, `DATABRICKS_TOKEN` (PAT fallback), `DATABRICKS_CLIENT_ID` + `DATABRICKS_CLIENT_SECRET` (M2M when confirmed); note to upgrade to GitHub OIDC federated identity in MVP-2 once Free Edition support confirmed
- [x] T048 [US5] Audit and complete dbt `meta:` coverage across all schema YML files: for every model in `dbt/models/staging/`, `dbt/models/silver/`, `dbt/models/gold/` verify (a) model-level `description` and `meta: {domain: personal_finance, layer, stereotype, grain, sensitivity, owner: operator, update_strategy, refresh_cadence}` present, (b) every column has `description` and `meta: {stereotype}` from the allowed vocabulary in data-model.md §4, (c) `counterparty_iban` in `fact_transaction` has `meta: {pii_category: account_number}`; run `dbt docs generate --target dev` then execute the Scenario 8 Python metadata check from quickstart.md; fix all gaps until 0 missing descriptions reported

**Checkpoint**: US5 complete. `dbt docs generate` + Scenario 8 check reports 0 missing descriptions.

---

## Phase 8: Polish & Cross-Cutting Concerns

**Purpose**: Final integration validation, regression baseline, and documentation closure

- [x] T058 [P] Fix `databricks/targets/dev.yml`: remove `warehouse_id` from variables (was set to broken `${var.BUNDLE_VAR_*}` syntax or `""`); add inline comment explaining that `warehouse_id` and `operator_email` are injected via `BUNDLE_VAR_*` env vars. Satisfies FR-021 — no secret in committed file, fail-loud if unset.
- [x] T059 [P] Fix `databricks/targets/prod.yml`: same as T058 — remove `warehouse_id` and `operator_email` lines, add same comment. Variable injection via `BUNDLE_VAR_warehouse_id` / `BUNDLE_VAR_operator_email`.
- [x] T060 Add `BUNDLE_VAR_warehouse_id: ${{ secrets.DATABRICKS_WAREHOUSE_ID }}` and `BUNDLE_VAR_operator_email: ${{ secrets.OPERATOR_EMAIL }}` to the `env:` block of both `deploy-dev` and `deploy-prod` jobs in `.github/workflows/deploy.yml`. Also add `DATABRICKS_WAREHOUSE_ID` and `OPERATOR_EMAIL` to the GitHub Actions secrets table in `docs/setup.md` Step 8.
- [x] T061 [P] Update `docs/setup.md` prod deploy note: replace stale text claiming `warehouse_id` has an empty default with accurate description of the `BUNDLE_VAR_*` injection mechanism and the fail-loud behaviour when unset.
- [x] T049 [P] Run full `pytest tests/unit/` suite and confirm all tests pass; fix any failures; record final test count in commit message
- [x] T050 [P] Run `dbt deps && dbt seed --target dev && dbt run --target dev && dbt test --target dev` against dev workspace; all dbt tests must pass including `assert_fact_transaction_100pct_coverage`, `assert_rescued_data_empty`, and all standard unique/not_null/relationships tests; record output for SC-005 verifiability
- [x] T051 Run quickstart.md Scenarios 1–10 against dev environment; record actual vs expected outcomes for each scenario; note any Free Edition latency observations vs SC-011 target; update quickstart.md with any corrections discovered during execution
- [x] T052 [P] Update `specs/001-mvp1-finance-pipeline/plan.md` Phase Outputs table: mark `tasks.md` ✅ Complete with today's date; verify all other artifact paths are accurate
- [x] T053 Amend `docs/adr/ADR-001-architecture.md`
- [x] T054 [US1] Update `databricks/resources/workflow.yml`
- [x] T055 Fix `.github/workflows/ci.yml` bundle-validate step: replace `pip install databricks-cli` with the curl installer (`curl -fsSL https://raw.githubusercontent.com/databricks/setup-cli/main/install.sh | sh`) per the Toolchain Registry and Constitution Principle XIV; add a `databricks --version` assertion immediately after install to fail fast if the wrong CLI version is installed. [H2 — HIGH: constitution violation, INC-001 exact failure mode]
- [x] T056 Update `README.md` SC-011 latency caveat: replace "cold-start on Free Edition Job Compute may reach 7–10 minutes" with "cold-start on Free Edition serverless may reach 5–7 minutes"; remove any reference to "schedule wait" from the latency breakdown. [M1 — MEDIUM]
- [x] T057 Stage and commit all outstanding unstaged INC-001/INC-002 fixes as a single atomic commit — must run after T055 and T056 so their changes are included. Files: `.env.example`, `databricks/databricks.yml`, `databricks/resources/dashboard.yml`, `databricks/resources/pipeline.yml`, `databricks/resources/workflow.yml`, `databricks/targets/dev.yml`, `docs/setup.md`, `scripts/setup_uc.sh`, `.specify/memory/constitution.md`, `.specify/templates/plan-template.md`, `.specify/templates/tasks-template.md`, `docs/ai-incidents.md`, `docs/adr/ADR-001-architecture.md`, `specs/001-mvp1-finance-pipeline/spec.md`, `specs/001-mvp1-finance-pipeline/plan.md`, `specs/001-mvp1-finance-pipeline/tasks.md`. Commit message: "Fix INC-001/INC-002 post-incident corrections and update trigger to file_arrival". [M2 — MEDIUM]: remove the `schedule:` block (the three lines: `quartz_cron_expression: "0 0/5 * * * ?"`, `timezone_id: Europe/Amsterdam`, `pause_status: UNPAUSED`) and the `schedule:` key itself; replace with a `trigger:` block at the same indentation level containing `file_arrival: url: ${var.volume_path}, min_time_between_triggers_seconds: 60` and `pause_status: UNPAUSED` as a sibling of `file_arrival` (not nested inside it). Satisfies FR-018 and SC-001 per spec clarification 2026-06-20. to reflect the updated trigger decision: (1) in the Decision/Chosen Approach section, change the recorded trigger from "5-minute Workflow cron schedule" to "`file_arrival` trigger (`min_time_between_triggers_seconds: 60`) on the ingestion Volume path"; (2) in the Alternatives Considered/Rejected section, move "file-arrival trigger" out of the rejected list and replace it with "5-minute cron schedule" as the rejected alternative, with rationale: "polls regardless of file activity — wasteful and adds up to 5-min unnecessary latency"; (3) in the latency budget, remove the "schedule wait (0–5 min)" component and replace with "file_arrival trigger latency (~0–5 s)"; update the cold-start caveat from "Free Edition Job Compute 7–10 min" to "serverless 5–7 min"; (4) update the Mermaid diagram edge label from `5-min Workflow trigger` to `file_arrival trigger` if it appears in the ADR

- [x] T062 Fix `pipeline/pipeline.py` `_all_canonical_candidates` struct field cast aliases: add `.alias("tx_idx_in_entry")`, `.alias("amount")`, and `.alias("reversal_indicator")` to the three `.cast()` expressions that were missing them. Root cause: Spark does not reliably preserve the column name when casting a struct field access without an explicit alias — the missing `.alias("amount")` caused `@dlt.expect_or_drop("amount_positive", "amount > 0")` and `quarantine_transaction`'s `.filter(_DQ_FAILURE_CONDITION)` to fail at pipeline execution time with "column `amount` cannot be resolved". Note: `.to_date()` and `.to_timestamp()` calls in the same select already had explicit aliases and were unaffected; any future cast on a struct field projection must include `.alias()`.
- [x] T063 Fix `make upload` target in `Makefile`: replace `databricks fs cp` with `curl` + REST Files API (`PUT /api/2.0/fs/files/`) to work around CLI bug where `databricks fs cp` calls `HEAD /api/2.0/fs/directories/<path>` before writing — an empty UC volume returns 404, causing the CLI to abort with "Bad Request". The REST Files API writes unconditionally with no prior directory check. Token via `$(eval _TOKEN := $(shell databricks auth token --output json 2>/dev/null | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])"))`. `DATABRICKS_HOST` already in `.env`, exported via `include .env; export`. See fix plan in `docs/fix-upload-empty-volume.md`.
- [x] T064 Consolidate `pipeline/requirements.txt` and `data/synthetic/requirements.txt` into `pyproject.toml` as the single dependency source of truth: `[project.dependencies]` (core: `pyyaml`, `lxml`, `databricks-sdk`) plus `[project.optional-dependencies]` groups `synthetic` (`faker`, `jinja2`, `xmlschema`) and `dev` (`pytest`, `ruff`, self-referencing `synthetic` — needed because `tests/unit/test_generator.py` spawns `generator.py` via `sys.executable` in the same venv). Add `requires-python = ">=3.11"` and a committed `.python-version` (`3.11`) so `uv` always resolves the project's declared interpreter rather than whatever bare `python3` happens to be first on `PATH`. Root cause this fixes: local `.venv` had drifted to Python 3.10 (no `requires-python` previously set), so `uv run pytest` failed on `from datetime import UTC` (3.11+ only, introduced by the checkpoint-path fix's `timezone.utc` → `UTC` cleanup) even though CI passed (CI pins 3.11 explicitly via `actions/setup-python`). Update `.github/workflows/ci.yml` `validate` and `test` jobs to install via `astral-sh/setup-uv@v5` + `uv sync --extra dev` instead of three independently-maintained `pip install` lists. Update all `pip install -r data/synthetic/requirements.txt` / bare `python ...` invocations referencing generator or project deps in `README.md`, `data/synthetic/README.md`, and `specs/001-mvp1-finance-pipeline/quickstart.md` to `uv sync --extra synthetic` / `uv run python ...`. Add a Toolchain Registry table to `plan.md` Technical Context (previously missing, required by Constitution Principle "Toolchain Consistency") recording `uv`, Databricks CLI, and `dbt-databricks` install methods.
- [x] T065 Eliminate duplicate warehouse-ID env vars: `dbt/profiles.yml.example` previously read `env_var('DATABRICKS_WAREHOUSE_ID_DEV')` / `env_var('DATABRICKS_WAREHOUSE_ID_PROD')` for its `dev`/`prod` outputs, while the Asset Bundle deploy separately required `BUNDLE_VAR_warehouse_id` (fixed DAB convention, not renameable) — same underlying warehouse ID, three different env var names in circulation (`DATABRICKS_WAREHOUSE_ID_DEV`, `_PROD`, `BUNDLE_VAR_warehouse_id`) invited exactly the kind of bridging error already logged in `docs/ai-incidents.md:41`. Changed both `profiles.yml.example` outputs to read `env_var('BUNDLE_VAR_warehouse_id')` — consistent with `databricks.yml` already treating `warehouse_id` as one non-per-target variable (dev/prod share a warehouse on Free Edition). Removed `DATABRICKS_WAREHOUSE_ID_DEV`/`_PROD` from `.env.example`, `docs/setup.md` Step 6, and `README.md`. Also fixed a pre-existing staleness in `docs/adr/ADR-003-secrets-management.md`'s GitHub Actions secrets table, which still listed `DATABRICKS_WAREHOUSE_ID_DEV`/`_PROD` as secret names — actual secret (per T060/`deploy.yml`) is the single `DATABRICKS_WAREHOUSE_ID`, plus `OPERATOR_EMAIL` was missing from the table entirely. Updated `.github/workflows/ci.yml` `dbt-compile` job's stub env (`DATABRICKS_WAREHOUSE_ID_DEV: ci-stub` → `BUNDLE_VAR_warehouse_id: ci-stub`) — `dbt parse` would otherwise fail once `profiles.yml.example` stopped reading the old name. `docs/ai-incidents.md:41` (the historical incident record of the original bridging mistake) intentionally left unchanged.
- [x] T066 Move `databricks.yml` (DAB bundle root) from `databricks/databricks.yml` to the repo root — see INC-004 in `docs/ai-incidents.md`. The Databricks CLI only searches the current directory and its ancestors for `databricks.yml`, never descendants, so `databricks bundle validate/deploy` run from the repo root (as `.github/workflows/ci.yml`'s `bundle-validate` job and both `deploy.yml` jobs already did, and as a developer naturally would) failed with "unable to locate bundle root" — this affected CI/CD, not just local convenience. Updated `include:` to `databricks/resources/pipeline.yml`, `databricks/resources/workflow.yml`, `databricks/targets/dev.yml`, `databricks/targets/prod.yml`; updated `sync.paths` from `../pipeline`-style (relative to old root `databricks/`) to `pipeline`, `contracts`, `dbt`, `data/schemas`, `databricks` (relative to new root, the repo root); verified via `databricks bundle validate --output json` that `databricks/resources/pipeline.yml`'s `file: path: ../../pipeline/pipeline.py` still resolves correctly (DAB resolves `file:` library paths relative to the declaring resource file, not the bundle root, so it needed no change). Removed `cd $(DATABRICKS_DIR) &&` from all `Makefile` targets (`deploy`, `validate`, `destroy`, `run`). Fixed `databricks/targets/prod.yml`'s separate `mode: production` validation error ("must set workspace.root_path") by adding `workspace.root_path: /Workspace/Users/${workspace.current_user.userName}/.bundle/${bundle.name}/${bundle.target}` — dynamic per deploying user, not hardcoded, to stay stranger-runnable per Constitution Principle III. Added a local, gitignored `.databricks/bundle/dev/variable-overrides.json` (already covered by the `.databricks/` gitignore rule) so `databricks bundle deploy` with zero flags and zero env vars deploys to `dev`. Updated `docs/setup.md` Step 7, `specs/001-mvp1-finance-pipeline/plan.md` (Source Code tree, DAB variable wiring note), and `README.md`'s stale "5-minute Workflow trigger" text (superseded by the `file_arrival` trigger per T053/T057, missed in that pass). Verified `databricks bundle validate` passes with exit 0 for both `dev` (zero flags/env vars) and `prod` (explicit `--target prod` with `.env` sourced) from the repo root.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately
- **Foundational (Phase 2)**: Depends on Phase 1; **BLOCKS all user stories**
- **US1 (Phase 3)**: Depends on Foundational — MVP deliverable; no inter-story dependencies
- **US2 (Phase 4)**: Depends on Foundational + T014 (parser, for contract validation tests)
- **US3 (Phase 5)**: Depends on US1 T020 (fact_transaction must exist for 100% coverage test) + US2 T028 (generator needed for T037 fixture)
- **US4 (Phase 6)**: Depends on US1 T024 (workflow.yml must exist for CI bundle-validate) — can proceed in parallel with US2/US3
- **US5 (Phase 7)**: Depends on US1 T020 (dbt models must exist for meta: audit)
- **Polish (Phase 8)**: Depends on all stories complete

### User Story Dependencies

| Story | Depends On | Earliest Start |
|-------|-----------|----------------|
| US1 (P1) | Phase 2 only | After T011 |
| US2 (P2) | Phase 2 + T014 (parser) | After T014 |
| US3 (P3) | US1 T020 + US2 T028 | After T020 and T028 |
| US4 (P4) | US1 T024 | After T024 |
| US5 (P5) | US1 T020 | After T020 |

### Critical Path Within Phase 3 (US1)

```
T007 (base.py) ──┐
T012 (dedup.py) ──┤──→ T014 (parser) ──→ T015 (pipeline.py) ──→ T023 (pipeline.yml) ──→ T024 (workflow.yml)
T013 (error_store)┘

T016 (stg_canonical) ─┐
T017 (dim_account)    │
T018 (dim_date)       ├──→ T020 (fact_transaction) ──→ T025 (dashboard.yml)
T019 (dim_category)   │
T022 (sources.yml)    ┘
T021 (snapshot) — parallel with T020

T026 (parser tests) — parallel after T014
```

### Parallel Opportunities

**Phase 1**: T002, T003, T004, T005 all parallel after T001 (directories must exist)

**Phase 2**: T007, T008, T009, T011 parallel; T010 (databricks.yml) first (targets reference it)

**Phase 3 — Group A (parser stack)**:
```bash
# Parallel: T012 (dedup.py) & T013 (file_error_store.py)
# Then: T014 (parser.py) → T015 (pipeline.py) → T023 → T024
# Parallel: T026 (parser tests) after T014
```

**Phase 3 — Group B (dbt silver models — all parallel with each other)**:
```bash
# Parallel: T016 & T017 & T018 & T019 & T022
# Then: T020 (fact_transaction)
# Parallel: T021 (snapshot) with T020
# Then: T025 (dashboard.yml)
```

---

## Implementation Strategy

### MVP First — US1 Only

1. Complete Phase 1: Setup (T001–T005)
2. Complete Phase 2: Foundational (T006–T011) — CRITICAL: blocks everything
3. Complete Phase 3: US1 (T012–T026)
4. **STOP and VALIDATE**: `databricks bundle deploy --target dev`, upload `data/synthetic/sample/demo_2024_01.xml`, confirm dashboard shows categorized spending
5. If dashboard shows correct data, the MVP tracer bullet is complete

### Incremental Delivery

| Completed | Unlocks | Success Criteria Satisfied |
|-----------|---------|---------------------------|
| Phase 1+2 | Project skeleton | Compiles, structure correct |
| Phase 3 (US1) | Core pipeline + dashboard | SC-001, SC-004, SC-005, SC-011 |
| Phase 4 (US2) | Synthetic data + README | SC-002, SC-009 |
| Phase 5 (US3) | DQ assertions + alert | SC-003, SC-007, SC-010 |
| Phase 6 (US4) | CI/CD pipelines | SC-006 |
| Phase 7 (US5) | ADRs + catalog metadata | SC-008, FR-012, FR-013, FR-014 |
| Phase 8 | Full quickstart validation | All 11 SCs verified |

---

## Notes

- `[P]` tasks operate on different files with no intra-phase dependency — safe to run in parallel
- `contracts/abn_amro_camt053_v1.0.yaml` already exists at repo root — do not recreate
- Dashboard YAML (T025) should be authored in Databricks UI first then exported with `databricks dashboards get --id <id>` per R-005; the task creates a stub that is replaced by the export
- OAuth M2M vs PAT decision (R-002): attempt M2M; if `databricks service-principals create` fails on Free Edition, fall back to PAT and document in ADR-003
- `dbt test` on gold models requires bronze tables to be populated; run Lakeflow pipeline before `dbt test` in CI (use the committed synthetic dataset)
