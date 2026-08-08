# Quickstart Validation Guide: MVP-1 End-to-End Finance Pipeline

**Feature**: 001-mvp1-finance-pipeline | **Date**: 2026-06-13

This guide documents runnable validation scenarios proving the pipeline works end-to-end. It is the acceptance-test companion to [spec.md](spec.md). For the full data model, see [data-model.md](data-model.md). For source contracts, see [contracts/](contracts/).

---

## Prerequisites

| Requirement | Notes |
|------------|-------|
| Databricks Free Edition workspace | Sign up at databricks.com. One workspace is sufficient. |
| Databricks CLI installed locally | `pip install databricks-cli` or `brew install databricks` |
| CLI authenticated | `databricks auth login --host <workspace-url>` |
| dbt-databricks installed | `pip install dbt-databricks` |
| Python 3.11+ | For synthetic data generator |
| GitHub repository forked/cloned | Public repo; no maintainer secrets needed |

**Unity Catalog catalogs required** (created as setup step):
- `dev_personal_finance` — development environment
- `prod_personal_finance` — production environment

---

## Scenario 1: Synthetic Data Generator Produces Valid CAMT.053

**Validates**: FR-011, SC-009, spec clarification on reproducibility.

```bash
# Install generator dependencies
uv sync --extra synthetic

# Generate a demo dataset (deterministic, seeded)
uv run python data/synthetic/generator.py --seed 42 --months 6 --output data/synthetic/sample/

# Validate output against XSD
uv run python -m xmlschema data/synthetic/sample/*.xml --schema data/schemas/camt.053.001.02.xsd

# Validate against source contract
uv run python pipeline/parsers/abn_amro/camt053.py --validate-contract \
    --contract contracts/abn_amro_camt053_v1.0.yaml \
    data/synthetic/sample/*.xml
```

**Expected outcome**: All generated files pass XSD validation and source contract validation with zero errors. Script exits 0.

---

## Scenario 2: Deploy to Dev Environment

**Validates**: FR-010, SC-006 (dev does not affect prod), User Story 4.

```bash
# Authenticate CLI
databricks auth login --host <workspace-url>

# Validate bundle configuration
databricks bundle validate --target dev

# Deploy pipeline, workflow, and dashboard to dev
databricks bundle deploy --target dev
```

**Expected outcome**:
- A Lakeflow pipeline named `dev-personal-finance-ingest` appears in the Databricks Pipelines UI.
- A Workflow named `dev-personal-finance-trigger` appears in the Workflows UI (scheduled every 5 minutes).
- An AI/BI Dashboard named `dev-Personal Finance` appears in the Dashboards UI.
- The catalog `dev_personal_finance` exists in Unity Catalog with schemas: `bronze`, `silver`, `gold`.
- No changes are made to `prod_personal_finance`.

---

## Scenario 3: End-to-End Pipeline Run (SC-001, SC-011, SC-003)

**Validates**: FR-001 through FR-009, FR-018, SC-001, SC-011, User Story 1.

```bash
# Upload the committed demo dataset to the dev ingestion Volume
databricks fs cp data/synthetic/sample/demo_2024_01.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/

# The pipeline should auto-trigger within 5 minutes.
# Monitor pipeline run:
databricks pipelines get --pipeline-id <dev-pipeline-id>

# After pipeline completes, verify bronze tables:
databricks sql execute --warehouse-id <warehouse-id> \
    "SELECT COUNT(*) FROM dev_personal_finance.bronze.canonical_transaction"

# Run dbt transformation:
cd dbt/
dbt run --target dev

# Verify gold layer:
databricks sql execute --warehouse-id <warehouse-id> \
    "SELECT COUNT(*) FROM dev_personal_finance.gold.fact_transaction"
```

**Expected outcome**:
- The pipeline completes within 5 minutes of the file upload (SC-011).
- `bronze.canonical_transaction` contains one row per `<TxDtls>` element in the uploaded file.
- `gold.fact_transaction` row count = `bronze.canonical_transaction` row count (all records processed; none quarantined for a clean file).
- Dashboard refreshes and shows categorized spending for January 2024.

---

## Scenario 4: Record-Level Deduplication (FR-017)

**Validates**: Idempotency — re-running with the same file produces no new rows.

```bash
# Record current fact_transaction row count
BEFORE=$(databricks sql execute --warehouse-id <warehouse-id> \
    "SELECT COUNT(*) as cnt FROM dev_personal_finance.gold.fact_transaction" \
    --output tsv | tail -1)

# Re-upload the same file
databricks fs cp data/synthetic/sample/demo_2024_01.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/

# Wait for pipeline to complete, then re-run dbt
databricks pipelines start --pipeline-id <dev-pipeline-id>
sleep 60
cd dbt/ && dbt run --target dev

# Verify row count is unchanged
AFTER=$(databricks sql execute --warehouse-id <warehouse-id> \
    "SELECT COUNT(*) as cnt FROM dev_personal_finance.gold.fact_transaction" \
    --output tsv | tail -1)

echo "Before: $BEFORE | After: $AFTER"
# Expected: BEFORE == AFTER
```

---

## Scenario 5: Data Quality — DQ Failures Route to Quarantine (SC-010, FR-004)

**Validates**: User Story 3 acceptance scenarios 1 & 2.

The synthetic data generator can produce a file with deliberately invalid records (missing booking_date, zero amount):

```bash
# Generate a file with 10 valid + 2 invalid records
uv run python data/synthetic/generator.py --seed 42 --months 1 \
    --inject-invalid 2 --output /tmp/dq_test/

# Upload to dev ingestion Volume
databricks fs cp /tmp/dq_test/demo_with_errors.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/

# After pipeline completes:
# Check quarantine table
databricks sql execute --warehouse-id <warehouse-id> "
SELECT failure_reason, COUNT(*) as cnt
FROM dev_personal_finance.bronze.quarantine_transaction
GROUP BY failure_reason"
```

**Expected outcome**:
- 2 records appear in `quarantine_transaction` with `failure_reason` identifying the violated expectation.
- 10 valid records appear in `canonical_transaction` and flow through to `fact_transaction`.
- `quarantine row count + fact_transaction new rows = total input records` (SC-003: 100% accounting).

---

## Scenario 6: Unparseable File Logged (FR-019)

**Validates**: Edge case — corrupt file does not halt the pipeline.

```bash
# Create a corrupt XML file
echo "not xml content" > /tmp/corrupt.xml

# Upload alongside a valid file
databricks fs cp /tmp/corrupt.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/
databricks fs cp data/synthetic/sample/demo_2024_02.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/

# After pipeline completes:
# Verify corrupt file logged
databricks sql execute --warehouse-id <warehouse-id> "
SELECT file_name, error_reason
FROM dev_personal_finance.bronze.file_error_log
ORDER BY error_timestamp DESC LIMIT 5"

# Verify valid file WAS processed
databricks sql execute --warehouse-id <warehouse-id> "
SELECT COUNT(*) FROM dev_personal_finance.bronze.canonical_transaction
WHERE source_file_name = 'demo_2024_02.xml'"
```

**Expected outcome**:
- `corrupt.xml` appears in `file_error_log` with a descriptive error reason.
- `demo_2024_02.xml` transactions appear in `canonical_transaction` (pipeline continued processing).

---

## Scenario 7: Retroactive Re-Categorization (FR-007, spec clarification Q1)

**Validates**: Updating category rules re-categorizes historical data automatically.

```bash
# Note current category for a transaction (e.g., Albert Heijn → Groceries)
databricks sql execute --warehouse-id <warehouse-id> "
SELECT description, category_sk
FROM dev_personal_finance.gold.fact_transaction
WHERE description ILIKE '%albert heijn%'
LIMIT 1"

# Update category_rules.csv: move Albert Heijn to 'Household'
# (edit dbt/seeds/category_rules.csv)
vi dbt/seeds/category_rules.csv

# Re-seed and re-run dbt
cd dbt/
dbt seed --target dev --select category_rules
dbt run --target dev --select fact_transaction

# Verify re-categorization
databricks sql execute --warehouse-id <warehouse-id> "
SELECT description, category_sk
FROM dev_personal_finance.gold.fact_transaction
WHERE description ILIKE '%albert heijn%'
LIMIT 1"
```

**Expected outcome**: The same transaction now shows `category_sk` pointing to `'Household'`. No re-ingestion or manual backfill was required.

---

## Scenario 8: Metadata Coverage (SC-008, FR-013)

**Validates**: Every model and column has a description and meta: block.

```bash
cd dbt/

# Run dbt docs generate — this compiles all metadata
dbt docs generate --target dev

# Check for missing descriptions (should return 0 rows)
python -c "
import json
with open('target/catalog.json') as f:
    catalog = json.load(f)
missing = [
    f'{node}.{col}'
    for node, node_data in catalog['nodes'].items()
    for col, col_data in node_data['columns'].items()
    if not col_data.get('comment')
]
print(f'Missing descriptions: {len(missing)}')
for m in missing: print(m)
"
```

**Expected outcome**: Zero columns missing descriptions. All models and columns have `comment` populated from `schema.yml` descriptions.

---

## Scenario 9: Dashboard Shows Spending by Category (SC-005)

**Manual validation** (no CLI): Open the dev dashboard in the Databricks UI.

**Expected outcome**:
- Dashboard loads without error.
- A chart shows spending by category (bar or line chart).
- Time filter controls allow switching between month and quarter view.
- Category totals in the dashboard match the following query:
  ```sql
  SELECT c.category_name, SUM(ABS(f.signed_amount)) AS total_spend
  FROM dev_personal_finance.gold.fact_transaction f
  JOIN dev_personal_finance.silver.dim_category c USING (category_sk)
  WHERE f.credit_debit_indicator = 'DBIT'
  GROUP BY c.category_name
  ORDER BY total_spend DESC
  ```

---

## Scenario 10: Production Deploy (SC-006)

**Validates**: Dev changes do not affect prod; prod deploys cleanly.

```bash
# Deploy to prod
databricks bundle deploy --target prod

# Verify prod catalog exists and is independent
databricks sql execute --warehouse-id <warehouse-id> \
    "SHOW SCHEMAS IN prod_personal_finance"

# Confirm dev data is NOT in prod
databricks sql execute --warehouse-id <warehouse-id> \
    "SELECT COUNT(*) FROM prod_personal_finance.gold.fact_transaction"
# Expected: 0 (prod is clean until real data is ingested there)
```

---

## dbt Test Suite

Run the full dbt test suite after any pipeline run:

```bash
cd dbt/
dbt test --target dev
```

**Expected outcome**: All tests pass. Key tests:
- `unique` on `fact_transaction.source_row_hash`
- `not_null` on `fact_transaction.category_sk`, `booking_date`, `amount`
- `relationships` from fact to all dimension FKs
- `accepted_values` on `credit_debit_indicator`, `status`
- Custom `assert_rescued_data_empty` on `canonical_transaction`
