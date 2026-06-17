# Personal Finance Pipeline

A personal finance data pipeline on **Databricks Free Edition** — and a data engineering portfolio piece demonstrating production-grade practices on a zero-cost platform.

**Dual mandate**: transforms ABN AMRO bank exports into actionable spending insights, while showcasing Lakeflow, dbt, Unity Catalog, Databricks Asset Bundles, and GitHub Actions CI/CD.

---

## Architecture

```mermaid
flowchart LR
    subgraph Operator
        A[Bank export\nCAMT.053 XML]
    end
    subgraph Volume
        B[/ingestion/camt053/]
    end
    subgraph Lakeflow TRIGGERED
        C[Auto Loader] --> D[bronze.raw_camt053]
        D --> E[Parser + Contract]
        E -->|valid| F[bronze.canonical_transaction]
        E -->|DQ fail| G[bronze.quarantine_transaction]
        E -->|parse error| H[bronze.file_error_log]
    end
    subgraph dbt Kimball Star
        F --> I[stg_canonical_transaction]
        I --> J[dim_account] & K[dim_date] & L[dim_category] & M[fact_transaction]
    end
    M --> N[AI/BI Dashboard]
    A -->|manual upload| B --> C
```

See [ADR-001](docs/adr/ADR-001-architecture.md) for full architecture rationale and SC-011 latency budget.

---

## Prerequisites

| Requirement | Notes |
|------------|-------|
| [Databricks Free Edition](https://www.databricks.com/try-databricks) | One workspace, Unity Catalog enabled |
| [Databricks CLI](https://docs.databricks.com/dev-tools/cli/index.html) ≥ 0.200 | `brew install databricks` or `pip install databricks-cli` |
| Python 3.11+ | For parser, generator, and tests |
| [dbt-databricks](https://docs.getdbt.com/docs/core/connect-data-platform/databricks-setup) | `pip install dbt-databricks` |

---

## Setup

### 1. Clone and configure

```bash
git clone https://github.com/YOUR_USERNAME/personal-finance.git
cd personal-finance

cp .env.example .env
# Fill in DATABRICKS_HOST, DATABRICKS_WAREHOUSE_ID_DEV, DBT_TOKEN
```

### 2. Create Unity Catalog resources (one-time)

```bash
databricks auth login --host <your-workspace-url>
bash scripts/setup_uc.sh
```

This creates:
- `dev_personal_finance` and `prod_personal_finance` catalogs
- `bronze`, `silver`, `gold` schemas in each
- `ingestion/camt053` Volume for file drops

### 3. Deploy to dev

```bash
databricks bundle deploy --target dev
```

This deploys the Lakeflow pipeline, 5-minute Workflow trigger, and AI/BI Dashboard.

### 4. Configure dbt profile

```bash
cp dbt/profiles.yml.example ~/.dbt/profiles.yml
# Update with your warehouse http_path
```

---

## Running the Pipeline

### Drop a file

```bash
# Upload a CAMT.053 export to the ingestion Volume
databricks fs cp path/to/export.xml \
    dbfs:/Volumes/dev_personal_finance/ingestion/camt053/
```

The Workflow triggers automatically within 5 minutes. Monitor in the Databricks Workflows UI.

> **SC-011 note**: The 5-minute target is best-effort. Cold-start on Free Edition Job Compute may take 7–12 minutes. See [ADR-001](docs/adr/ADR-001-architecture.md).

### Use the committed demo dataset

```bash
# All 20 demo files at once
for f in data/synthetic/sample/demo_*.xml; do
    databricks fs cp "$f" dbfs:/Volumes/dev_personal_finance/ingestion/camt053/
done
```

---

## Synthetic Data Generator

Generates deterministic, schema-valid CAMT.053 files — no real financial data involved.

```bash
pip install -r data/synthetic/requirements.txt

# Generate demo dataset (deterministic, seed=42)
python data/synthetic/generator.py --seed 42 --months 20 --output data/synthetic/sample/

# Generate DQ test fixture (with 2 invalid records)
python data/synthetic/generator.py --seed 999 --months 1 --inject-invalid 2 --output tests/fixtures/
```

See [data/synthetic/README.md](data/synthetic/README.md) for expected record counts.

---

## Tests

```bash
pip install pytest faker jinja2 xmlschema lxml pyyaml
python -m pytest tests/unit/ -v
```

Key test coverage:
- Parser field extraction and hash stability
- Contract validation (valid + invalid files)
- Generator determinism and XSD validity
- Quarantine routing assertions (DQ violations)

---

## dbt

```bash
cd dbt/
dbt deps                           # Install dbt_utils
dbt seed --select category_rules   # Load categorization rules
dbt run --target dev               # Run all models
dbt test --target dev              # Run all tests including 100% coverage check
dbt docs generate --target dev     # Generate catalog docs
```

Category rules live in `dbt/seeds/category_rules.csv`. Edit and re-run `dbt seed && dbt run` to retroactively re-categorize all historical transactions.

---

## CI/CD

| Trigger | Action |
|---------|--------|
| Pull request to `main` | XSD validation, contract validation, unit tests, dbt compile, bundle validate |
| Push to `main` | Deploy to `dev` |
| GitHub Release published | Deploy to `prod` |

GitHub Actions secrets required: `DATABRICKS_HOST`, `DATABRICKS_TOKEN`. See [ADR-003](docs/adr/ADR-003-secrets-management.md).

---

## Portfolio Showcase

This project demonstrates:

| Practice | Implementation |
|----------|---------------|
| Lakeflow / Spark Declarative Pipelines | `pipeline/pipeline.py` — Auto Loader + `expect_or_drop` DQ |
| Contract-driven ingestion | `contracts/abn_amro_camt053_v1.0.yaml` — validated at parse time |
| Kimball dimensional modelling | `dbt/models/gold/fact_transaction.sql` — star schema with dedup |
| Metadata-driven catalog | All dbt models carry `meta: {stereotype, grain, sensitivity, pii_category}` |
| Retroactive categorization | `category_rules.csv` seed + REGEXP_LIKE — no backfill command needed |
| Environment isolation | DAB `dev` / `prod` targets — separate UC catalogs |
| Infrastructure as code | Databricks Asset Bundles — pipeline, workflow, dashboard in YAML |
| Reproducibility | Seeded synthetic data generator — zero maintainer credentials needed |

**Architecture decisions**: [ADR-001](docs/adr/ADR-001-architecture.md) · [ADR-002](docs/adr/ADR-002-schema-evolution.md) · [ADR-003](docs/adr/ADR-003-secrets-management.md)

**Detailed validation**: [specs/001-mvp1-finance-pipeline/quickstart.md](specs/001-mvp1-finance-pipeline/quickstart.md)

---

## Data Privacy

- Synthetic data only in this repository — see `data/synthetic/`
- Real bank exports are never committed (`.gitignore` enforced)
- `counterparty_iban` tagged `pii_category: account_number` in catalog
- See [ADR-003](docs/adr/ADR-003-secrets-management.md) for secrets handling
