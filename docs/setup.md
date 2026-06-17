# Setup Guide: GitHub Actions & Databricks

Step-by-step instructions for getting MVP-1 running end-to-end.

---

## Part 1: Databricks Setup

### Step 1 — Install the Databricks CLI

```bash
pip install databricks-cli
```

Verify: `databricks --version` should show ≥ 0.200.

### Step 2 — Authenticate the CLI

```bash
databricks auth login --host https://your-workspace.azuredatabricks.net
```

This opens a browser to complete OAuth login. Your workspace URL is on the Databricks homepage after logging in.

### Step 3 — Get your SQL Warehouse ID

In the Databricks UI: **SQL** → **SQL Warehouses** → click your warehouse → **Connection details** tab. Copy the value after `/sql/1.0/warehouses/` — that's your warehouse ID.

If no warehouse exists, create one: SQL → SQL Warehouses → Create → Serverless or Starter.

### Step 4 — Create a Personal Access Token

In the Databricks UI: click your name (top right) → **Settings** → **Developer** → **Access tokens** → **Generate new token**. Set a long expiry (e.g. 365 days). Copy it — you only see it once.

### Step 5 — Create Unity Catalog resources (one-time)

```bash
bash scripts/setup_uc.sh
```

This creates: `dev_personal_finance` and `prod_personal_finance` catalogs, `bronze`/`silver`/`gold` schemas in each, and the `ingestion/camt053` Volume.

### Step 6 — Create your local `.env`

```bash
cp .env.example .env
```

Edit `.env` and fill in:
- `DATABRICKS_HOST` — your workspace URL (e.g. `https://adb-1234567890.azuredatabricks.net`)
- `DATABRICKS_WAREHOUSE_ID_DEV` — the warehouse ID from Step 3
- `DBT_TOKEN` — the PAT from Step 4

### Step 7 — Deploy to dev

```bash
databricks bundle deploy --target dev \
  --var warehouse_id=YOUR_WAREHOUSE_ID \
  --var operator_email=YOUR_EMAIL
```

Replace `YOUR_WAREHOUSE_ID` (the same ID from Step 3) and `YOUR_EMAIL` (where failure alerts go).

Verify in the Databricks UI: **Workflows** should show `dev-personal-finance-trigger`, and **Delta Live Tables** should show `dev-personal-finance-ingest`.

---

## Part 2: GitHub Actions Setup

### Step 8 — Add GitHub Actions secrets

In your GitHub repo: **Settings** → **Secrets and variables** → **Actions** → **New repository secret**. Add these two:

| Secret name | Value |
|---|---|
| `DATABRICKS_HOST` | Your workspace URL (same as `.env`) |
| `DATABRICKS_TOKEN` | The PAT from Step 4 |

### Step 9 — Add GitHub Actions environments

The deploy workflow uses GitHub Environments to separate dev and prod deploys.

In GitHub: **Settings** → **Environments** → **New environment**. Create two:
- `dev`
- `prod`

No additional configuration needed — the environments just need to exist.

### Step 10 — Verify CI works

Push a branch or open a PR to `main`. In GitHub: **Actions** tab → you should see the **CI** workflow run four jobs: `Validate XSD & Contract`, `Unit Tests`, `dbt Parse`, `Bundle Validate`. All four should go green.

If `Bundle Validate` fails, it usually means `DATABRICKS_HOST` or `DATABRICKS_TOKEN` is wrong — double-check the secret values.

### Step 11 — Verify the deploy gate

Merge a PR to `main`. In GitHub Actions you should see:
1. **CI** workflow runs first
2. Once CI passes, **Deploy** workflow triggers automatically and deploys to dev

The deploy only fires if CI succeeds — if CI fails, no deploy happens.

---

## Part 3: First end-to-end run

### Step 12 — Upload a demo file

```bash
databricks fs cp data/synthetic/sample/demo_2024_01.xml \
  dbfs:/Volumes/dev_personal_finance/ingestion/camt053/
```

### Step 13 — Watch it run

In the Databricks UI: **Workflows** → `dev-personal-finance-trigger` → **Run now** (or wait up to 5 minutes for the schedule). Monitor the three tasks: `task-ingest` → `task-transform` → `task-check-errors`.

Expect 7–12 minutes on first run (cold cluster start). Subsequent runs are faster.

### Step 14 — Check the results

In the Databricks UI: **SQL Editor**, run:

```sql
SELECT COUNT(*) FROM dev_personal_finance.gold.fact_transaction;

SELECT category_name, SUM(ABS(signed_amount)) AS total
FROM dev_personal_finance.gold.fact_transaction
JOIN dev_personal_finance.silver.dim_category USING (category_sk)
WHERE credit_debit_indicator = 'DBIT'
GROUP BY category_name ORDER BY total DESC;
```

You should see categorised spending across Groceries, Transport, Utilities, etc.

---

## Prod deploy (when ready)

Publish a GitHub Release (any tag). The **Deploy** workflow will run `databricks bundle deploy --target prod` automatically. Prod uses a completely separate catalog (`prod_personal_finance`) and is untouched by dev runs.

> **Note**: `warehouse_id` and `operator_email` must be provided at deploy time. Currently they have empty defaults so `bundle validate` passes in CI, but the dbt task will fail without a real warehouse ID. Pass them as `--var` flags or add them as GitHub secrets referenced in `deploy.yml`. See `databricks/targets/prod.yml`.

---

## Secrets reference

See [ADR-003](adr/ADR-003-secrets-management.md) for the full tiered secrets strategy (local `.env` → GitHub Actions secrets → DAB variable substitution).
