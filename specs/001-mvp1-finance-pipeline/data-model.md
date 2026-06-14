# Data Model: MVP-1 End-to-End Finance Pipeline

**Feature**: 001-mvp1-finance-pipeline | **Date**: 2026-06-13
**Spec**: [spec.md](spec.md) | **Plan**: [plan.md](plan.md)

This document is the exhaustive data model reference. It covers the canonical bronze-standardized schema (with CAMT.053 XPath mappings), all silver dimension models, the gold fact model, and supporting tables. Types are Spark/Delta SQL types. XPaths are relative to the XML root `BkToCstmrStmt`.

---

## Unity Catalog Namespace Convention

```
<env>_personal_finance.<layer>.<model>

Environments : dev, prod
Layers       : bronze, silver, gold
```

Example fully-qualified names:
- `dev_personal_finance.bronze.raw_camt053`
- `dev_personal_finance.bronze.canonical_transaction`
- `dev_personal_finance.silver.dim_account`
- `dev_personal_finance.gold.fact_transaction`

---

## Entity Relationship Overview

```
                      ┌──────────────────┐
                      │  canonical_      │  (bronze-standardized)
                      │  transaction     │
                      └────────┬─────────┘
                               │ source_row_hash (MERGE key)
                               ▼
                      ┌──────────────────┐
                      │ fact_transaction  │  (gold)
                      └──┬──────┬────┬───┘
                         │      │    │
              account_sk │      │ date_sk    │ category_sk
                         ▼      ▼            ▼
               ┌─────────────┐ ┌──────────┐ ┌──────────────┐
               │ dim_account │ │ dim_date │ │ dim_category │
               └─────────────┘ └──────────┘ └──────────────┘

Error surfaces (bronze):
  raw_camt053         — verbatim Auto Loader output (permissive)
  file_error_log      — unparseable files (file-level errors)
  quarantine_transaction — record-level DQ failures
```

---

## 1. Bronze Layer

### 1.1 `bronze.raw_camt053` — Auto Loader Output (Raw Text)

Written directly by Auto Loader using `format("binaryFile")` — one row per file. The full XML content is stored verbatim as a STRING. No schema inference is performed at this layer; `_rescued_data` does not exist here. Schema drift is detected downstream: (1) the parser validates incoming files against `abn_amro_camt053_v1.0.yaml` (XPath-level contract check) and routes unparseable files to `file_error_log`; (2) `source_schema_version` in `canonical_transaction` captures the XML namespace URI for namespace-change drift signalling.

| Column | Spark Type | Source | Notes |
|--------|-----------|--------|-------|
| `_raw_xml` | STRING | Auto Loader `binaryFile` content (cast from BINARY) | Full XML content of the ingested file. Verbatim; never modified. |
| `source_file_name` | STRING | `_metadata.file_name` | Auto Loader metadata |
| `source_file_path` | STRING | `_metadata.file_path` | Auto Loader metadata |
| `source_file_modification_time` | TIMESTAMP | `_metadata.file_modification_time` | Auto Loader metadata |
| `ingested_at` | TIMESTAMP | `current_timestamp()` | Pipeline write timestamp |

**Write mode**: Append-only. Auto Loader checkpoint persisted at a configured Volume/DBFS path so only new files are processed per run.

---

### 1.2 `bronze.canonical_transaction` — Standardized Transactions

Output of the ABN AMRO CAMT.053 parser. One row per `<TxDtls>` element. This is the primary canonical contract.

#### Identity & Idempotency

| Column | Spark Type | CAMT.053 XPath | Notes |
|--------|-----------|----------------|-------|
| `source_row_hash` | STRING | computed | `SHA2(CONCAT_WS('\|', source_file_name, statement_id, COALESCE(transaction_ref,''), COALESCE(CAST(tx_idx_in_entry AS STRING),'0')), 256)`. File-scoped idempotency key. COALESCE required: `transaction_ref` may be null; omitting it from CONCAT_WS would cause hash collisions across `tx_idx_in_entry` positions. |
| `transaction_ref` | STRING | `Stmt/Ntry/NtryRef` | Entry reference from the bank. May be null. |
| `end_to_end_id` | STRING | `Stmt/Ntry/NtryDtls/TxDtls/Refs/EndToEndId` | End-to-end identifier set by the initiating party. |
| `mandate_id` | STRING | `Stmt/Ntry/NtryDtls/TxDtls/Refs/MndtId` | SEPA direct debit mandate ID. Null for credit transfers and card payments. |
| `tx_idx_in_entry` | INT | computed | Zero-based index of this `TxDtls` within its parent `Ntry`. Typically 0 for ABN personal accounts (1:1 entry-to-detail). |

#### Source Lineage

| Column | Spark Type | Value | Notes |
|--------|-----------|-------|-------|
| `source_bank` | STRING | `'abn_amro'` | Constant set by parser. |
| `source_format` | STRING | `'camt053'` | Constant set by parser. |
| `source_contract_version` | STRING | `'abn_amro_camt053_v1.0'` | Contract version this row was validated against. |
| `source_schema_version` | STRING | XML namespace URI | Extracted from root element namespace, e.g. `urn:iso:std:iso:20022:tech:xsd:camt.053.001.02`. Drift signal: a namespace change indicates a new schema version. |
| `statement_id` | STRING | `Stmt/Id` | Statement identifier. |
| `source_file_name` | STRING | `_metadata.file_name` | Originating file name. Included in `source_row_hash`. |
| `ingested_at` | TIMESTAMP | `current_timestamp()` | Timestamp of this row's write to canonical_transaction. |

#### Account (Statement Account)

| Column | Spark Type | CAMT.053 XPath | Notes |
|--------|-----------|----------------|-------|
| `account_iban` | STRING | `Stmt/Acct/Id/IBAN` | IBAN of the statement account (the operator's account). NOT NULL. |
| `account_currency` | STRING | `Stmt/Acct/Ccy` | Account currency. `'EUR'` for ABN AMRO NL accounts in MVP-1. |
| `account_name` | STRING | `Stmt/Acct/Nm` | Display name of the account. May be null. |
| `servicer_bic` | STRING | `Stmt/Acct/Svcr/FinInstnId/BIC` | Bank BIC, e.g. `'ABNANL2A'` for ABN AMRO. |

#### Core Transaction

| Column | Spark Type | CAMT.053 XPath | Notes |
|--------|-----------|----------------|-------|
| `booking_date` | DATE | `Stmt/Ntry/BookgDt/Dt` | Date the transaction was booked. NOT NULL. |
| `value_date` | DATE | `Stmt/Ntry/ValDt/Dt` | Value date (interest calculation date). May equal booking_date. |
| `amount` | DECIMAL(18,2) | `Stmt/Ntry/Amt` (text) | Transaction amount as a **positive magnitude**. The sign is determined by `credit_debit_indicator`. NOT NULL. |
| `currency` | STRING | `Stmt/Ntry/Amt/@Ccy` | Currency of the transaction amount. `'EUR'` in MVP-1. |
| `credit_debit_indicator` | STRING | `Stmt/Ntry/CdtDbtInd` | `'CRDT'` = money coming in; `'DBIT'` = money going out. NOT NULL. Accepted values: `['CRDT', 'DBIT']`. |
| `status` | STRING | `Stmt/Ntry/Sts/Cd` | `'BOOK'` (settled) or `'PDNG'` (pending). MVP-1 filters to `'BOOK'` only. |
| `reversal_indicator` | BOOLEAN | `Stmt/Ntry/RvslInd` | True if this entry reverses a previous one. Defaults false if absent. |

#### Counterparty

The counterparty direction depends on `credit_debit_indicator`:
- `DBIT` (outgoing): counterparty is the **Creditor** (who you paid).
- `CRDT` (incoming): counterparty is the **Debtor** (who paid you).

| Column | Spark Type | CAMT.053 XPath | Notes |
|--------|-----------|----------------|-------|
| `counterparty_name` | STRING | `DBIT` → `Stmt/Ntry/NtryDtls/TxDtls/RltdPties/Cdtr/Nm`; `CRDT` → `.../Dbtr/Nm` | Counterparty display name. May be null for some payment types. |
| `counterparty_iban` | STRING | `DBIT` → `.../CdtrAcct/Id/IBAN`; `CRDT` → `.../DbtrAcct/Id/IBAN` | Counterparty IBAN. May be null for card payments. |
| `counterparty_agent_bic` | STRING | `DBIT` → `.../CdtrAgt/FinInstnId/BIC`; `CRDT` → `.../DbtrAgt/FinInstnId/BIC` | Counterparty bank BIC. Often null. |

#### Description & Classification Inputs

| Column | Spark Type | CAMT.053 XPath | Notes |
|--------|-----------|----------------|-------|
| `description` | STRING | `Stmt/Ntry/AddtlNtryInf` | Free-text entry description — **primary categorization input** for ABN AMRO. Contains merchant name, reference, or payment description. |
| `remittance_unstructured` | STRING | `Stmt/Ntry/NtryDtls/TxDtls/RmtInf/Ustrd` | Unstructured remittance information. Secondary categorization input. |
| `additional_tx_info` | STRING | `Stmt/Ntry/NtryDtls/TxDtls/AddtlTxInf` | Additional transaction info at TxDtls level. May overlap with description. |
| `bank_transaction_code` | STRING | `Stmt/Ntry/BkTxCd/Domn/Cd` + `/Fmly/Cd` + `/SubFmlyCd` | Concatenated bank transaction code, e.g. `'PMNT/RCDT/ESCT'`. Useful for categorization heuristics. |

**NOT in canonical_transaction** (deferred or out of scope for MVP-1):
- `amount_eur` — multi-currency conversion deferred; all MVP-1 transactions are EUR
- `fx_rate`, `fx_rate_date` — same reason
- `category_*` — assigned in silver/gold transform, not at ingest
- `owner_*` — via bridge table in MVP-2

---

### 1.3 `bronze.quarantine_transaction` — DQ Failures

Record-level DQ failures from Lakeflow `expect_or_drop` expectations. Contains all columns of `canonical_transaction` plus:

| Column | Spark Type | Notes |
|--------|-----------|-------|
| `failure_reason` | STRING | The expectation name that was violated (e.g., `'booking_date_not_null'`). |
| `contract_version` | STRING | `source_contract_version` at time of quarantine. |
| `quarantined_at` | TIMESTAMP | Timestamp of quarantine write. |

---

### 1.4 `bronze.file_error_log` — Unparseable File Errors

File-level errors for files the parser cannot process at all (corrupt XML, wrong format, etc.).

| Column | Spark Type | Notes |
|--------|-----------|-------|
| `file_name` | STRING | Name of the offending file. |
| `file_path` | STRING | Full path in the Volume. |
| `error_reason` | STRING | Exception message or error code. |
| `error_timestamp` | TIMESTAMP | When the error was logged. |
| `pipeline_run_id` | STRING | Lakeflow pipeline run ID for correlation. |

An alert fires on any insert to this table (observable alert condition, FR-019).

---

## 2. Silver Layer

Managed by dbt. Source: `bronze.canonical_transaction` via `stg_canonical_transaction`.

### 2.1 Staging: `silver.stg_canonical_transaction`

Thin transformation layer over canonical_transaction. Derives signed amount; filters to BOOK status only.

| Column | Spark Type | Derivation |
|--------|-----------|-----------|
| *(all columns from canonical_transaction)* | — | Pass-through |
| `signed_amount` | DECIMAL(18,2) | `CASE WHEN credit_debit_indicator = 'CRDT' THEN amount ELSE -amount END`. Positive = inflow, negative = outflow. |

Filters applied: `status = 'BOOK'`.

---

### 2.2 `silver.dim_account`

One row per unique IBAN. SCD Type 1 (MERGE on `account_iban`; attributes overwritten on change; no history kept).

| Column | Spark Type | Source | meta: stereotype | Notes |
|--------|-----------|--------|-----------------|-------|
| `account_sk` | STRING | `MD5(account_iban)` | surrogate_key | Surrogate key. |
| `account_iban` | STRING | `stg_canonical_transaction.account_iban` | business_key | IBAN. NOT NULL. Unique. |
| `account_currency` | STRING | stg | attribute | Default account currency. |
| `account_name` | STRING | stg | attribute | Bank-provided account name. |
| `servicer_bic` | STRING | stg | attribute | Bank BIC. |
| `bank_name` | STRING | `CASE WHEN servicer_bic = 'ABNANL2A' THEN 'ABN AMRO' ELSE servicer_bic END` | attribute | Human-readable bank name; derived from BIC. |
| `account_type` | STRING | config seed or derived | attribute | `'current'` or `'savings'`; derived from account name patterns or config override. Defaults to `'current'`. |
| `first_seen_date` | DATE | `MIN(booking_date)` | attribute | Date of earliest transaction in this account. |
| `last_seen_date` | DATE | `MAX(booking_date)` | attribute | Date of most recent transaction. |
| `dbt_updated_at` | TIMESTAMP | `current_timestamp()` | audit | Last dbt run timestamp. |

**dbt config**: `unique_key = 'account_iban'`, `strategy = 'check'` or MERGE, `contract: enforced: true`.

---

### 2.3 `silver.dim_date`

Pre-populated calendar dimension. One row per day. Built once and extended as needed.

| Column | Spark Type | Derivation | meta: stereotype |
|--------|-----------|-----------|-----------------|
| `date_sk` | DATE | The date itself — surrogate key. | surrogate_key |
| `full_date` | DATE | Calendar date. | business_key |
| `year` | INT | `YEAR(full_date)` | attribute |
| `month` | INT | `MONTH(full_date)` (1–12) | attribute |
| `month_name` | STRING | e.g., `'January'` | attribute |
| `quarter` | INT | `QUARTER(full_date)` (1–4) | attribute |
| `quarter_name` | STRING | e.g., `'Q1'` | attribute |
| `week_number` | INT | ISO week number | attribute |
| `day_of_week` | INT | ISO: 1 = Monday … 7 = Sunday | attribute |
| `day_name` | STRING | e.g., `'Monday'` | attribute |
| `is_weekend` | BOOLEAN | `day_of_week IN (6, 7)` | attribute |
| `is_month_start` | BOOLEAN | `DAY(full_date) = 1` | attribute |
| `is_month_end` | BOOLEAN | `full_date = LAST_DAY(full_date)` | attribute |

**Population range**: `2017-01-01` through `2030-12-31` (13-year window; extend by changing `end_date` in the model).

**Build strategy**: `dbt_utils.date_spine` macro from `dbt-labs/dbt_utils` (declared in `dbt/packages.yml`). Materialized as a `table` (rebuilt on each `dbt run`; ~5,000 rows, negligible cost).

```sql
-- dim_date.sql (simplified)
WITH spine AS (
  {{ dbt_utils.date_spine(
      datepart = "day",
      start_date = "cast('2017-01-01' as date)",
      end_date   = "cast('2031-01-01' as date)"
  ) }}
)
SELECT
  date_day                                  AS date_sk,
  date_day                                  AS full_date,
  YEAR(date_day)                            AS year,
  MONTH(date_day)                           AS month,
  DATE_FORMAT(date_day, 'MMMM')            AS month_name,
  QUARTER(date_day)                         AS quarter,
  CONCAT('Q', QUARTER(date_day))            AS quarter_name,
  WEEKOFYEAR(date_day)                      AS week_number,
  DAYOFWEEK(date_day)                       AS day_of_week,   -- Spark: 1=Sun…7=Sat; remap to ISO in model
  DATE_FORMAT(date_day, 'EEEE')            AS day_name,
  DAYOFWEEK(date_day) IN (1, 7)            AS is_weekend,
  DAY(date_day) = 1                         AS is_month_start,
  date_day = LAST_DAY(date_day)             AS is_month_end
FROM spine
```

**`dbt/packages.yml`**:
```yaml
packages:
  - package: dbt-labs/dbt_utils
    version: [">=1.0.0", "<2.0.0"]
```

---

### 2.4 `silver.dim_category`

One row per spending category. Built from the `category_rules` seed. SCD Type 1.

| Column | Spark Type | Source | meta: stereotype | Notes |
|--------|-----------|--------|-----------------|-------|
| `category_sk` | STRING | `MD5(category_name)` | surrogate_key | |
| `category_name` | STRING | `category_rules` seed | business_key | Display name. NOT NULL. Unique. Includes `'Uncategorized'`. |
| `sort_order` | INT | seed | attribute | Display order for dashboards. |
| `is_active` | BOOLEAN | seed | attribute | Soft-disable a category without deleting it. |
| `dbt_updated_at` | TIMESTAMP | `current_timestamp()` | audit | |

**`seeds/category_rules.csv`** (the maintainable config, not dim_category itself):

| Column | Type | Example |
|--------|------|---------|
| `category_name` | STRING | `'Groceries'` |
| `pattern` | STRING | `'(?i)(albert.heijn\|jumbo\|lidl\|aldi)'` |
| `priority` | INT | `10` (lower = higher priority; first match wins) |

Updating this seed and running `dbt seed && dbt run` retroactively re-categorizes all historical `fact_transaction` rows.

**dbt snapshot** (`snapshots/dim_categorization_rule.sql`): tracks changes to `category_rules` over time, keyed on `(category_name, pattern)`. 5-line dbt config; audit log for "why did my category spend change?"

---

## 3. Gold Layer

### 3.1 `gold.fact_transaction`

The primary fact table. Grain: **one row per unique real-world financial transaction**, deduplicated across files by `transaction_natural_key`. Overlapping CAMT.053 exports (e.g., two date ranges covering the same period) are handled transparently: `canonical_transaction` retains all rows with their file-scoped `source_row_hash` for full provenance; `fact_transaction` deduplicates to one row per business transaction via a window function. Fully retroactively re-categorized on each dbt run.

| Column | Spark Type | Source | meta: stereotype | Notes |
|--------|-----------|--------|-----------------|-------|
| `transaction_sk` | STRING | `MD5(transaction_natural_key)` | surrogate_key | Surrogate key. Stable across re-runs and re-categorizations. |
| `transaction_natural_key` | STRING | derived | business_key | SHA-256(`account_iban \| booking_date \| amount \| credit_debit_indicator \| COALESCE(ntry_ref,'') \| COALESCE(end_to_end_id,'')`). Cross-file dedup key. MERGE key. NOT NULL. Unique. |
| `source_row_hash` | STRING | canonical_transaction | audit | File-scoped hash of the winning canonical row (earliest `ingested_at`). Traces back to bronze. |
| `account_sk` | STRING | dim_account | foreign_key | FK to `silver.dim_account`. NOT NULL. |
| `date_sk` | DATE | dim_date via booking_date | foreign_key | FK to `silver.dim_date`. NOT NULL. |
| `category_sk` | STRING | dim_category via rule match | foreign_key | FK to `silver.dim_category`. NOT NULL. `'Uncategorized'` if no rule matches. |
| `booking_date` | DATE | stg | degenerate_dimension | Denormalized for query convenience. |
| `value_date` | DATE | stg | attribute | |
| `signed_amount` | DECIMAL(18,2) | stg | measure | Positive = inflow, negative = outflow (EUR in MVP-1). |
| `amount` | DECIMAL(18,2) | stg | measure | Magnitude (always positive). |
| `currency` | STRING | stg | attribute | `'EUR'` in MVP-1. |
| `credit_debit_indicator` | STRING | stg | attribute | `'CRDT'` or `'DBIT'`. |
| `counterparty_name` | STRING | stg | attribute | |
| `counterparty_iban` | STRING | stg | attribute | PII. `meta.pii_category: account_number`. |
| `description` | STRING | stg | attribute | Free-text; primary categorization input. |
| `remittance_unstructured` | STRING | stg | attribute | |
| `bank_transaction_code` | STRING | stg | attribute | |
| `is_categorized` | BOOLEAN | derived | attribute | `FALSE` when category_name = `'Uncategorized'`. |
| `reversal_indicator` | BOOLEAN | stg | attribute | |
| `source_bank` | STRING | stg | attribute | `'abn_amro'` |
| `source_file_name` | STRING | stg | audit | File that provided the winning row. Traces to bronze. |
| `ingested_at` | TIMESTAMP | stg | audit | `ingested_at` of the winning canonical row. |
| `dbt_updated_at` | TIMESTAMP | `current_timestamp()` | audit | |

**dbt config**: `unique_key = 'transaction_natural_key'`, `contract: enforced: true`.

**Natural key caveat**: The `transaction_natural_key` formula relies on `ntry_ref` and `end_to_end_id` for differentiation of same-day same-amount transactions. In the pathological case where two genuinely distinct transactions on the same day share the same amount, direction, and both have null `ntry_ref` and `end_to_end_id`, one would be silently deduplicated. This is an acceptable risk at MVP-1 scale for a personal account; add `COALESCE(mandate_id,'')` to the formula if direct-debit collisions are observed.

**Cross-file dedup + category assignment logic** (in `fact_transaction.sql`):
```sql
WITH deduped AS (
  -- Pick one canonical row per natural key (earliest ingested wins)
  SELECT *,
    SHA2(CONCAT_WS('|', account_iban, CAST(booking_date AS STRING), CAST(amount AS STRING),
                   credit_debit_indicator, COALESCE(transaction_ref,''), COALESCE(end_to_end_id,'')), 256)
      AS transaction_natural_key,
    ROW_NUMBER() OVER (
      PARTITION BY account_iban, booking_date, amount, credit_debit_indicator,
                   COALESCE(transaction_ref,''), COALESCE(end_to_end_id,'')
      ORDER BY ingested_at ASC
    ) AS file_rank
  FROM {{ ref('stg_canonical_transaction') }}
),
ranked_rules AS (
  SELECT
    d.transaction_natural_key,
    rules.category_name,
    ROW_NUMBER() OVER (
      PARTITION BY d.transaction_natural_key
      ORDER BY rules.priority ASC
    ) AS match_rank
  FROM deduped d
  CROSS JOIN {{ ref('category_rules') }} rules
  WHERE d.file_rank = 1
    AND (REGEXP_LIKE(d.description, rules.pattern)
         OR REGEXP_LIKE(d.remittance_unstructured, rules.pattern))
),
best_match AS (
  SELECT transaction_natural_key, category_name
  FROM ranked_rules WHERE match_rank = 1
)
SELECT
  MD5(d.transaction_natural_key)                              AS transaction_sk,
  d.transaction_natural_key,
  d.source_row_hash,
  ...,
  COALESCE(bm.category_name, 'Uncategorized')                AS category_name,
  dc.category_sk
FROM deduped d
LEFT JOIN best_match bm USING (transaction_natural_key)
LEFT JOIN {{ ref('dim_category') }} dc
       ON dc.category_name = COALESCE(bm.category_name, 'Uncategorized')
WHERE d.file_rank = 1
```

---

## 4. `meta:` Blocks Reference

Every dbt model carries a `meta:` block in its `schema.yml`. Minimum required fields:

```yaml
# Model-level meta:
meta:
  domain: personal_finance
  layer: gold                    # bronze_raw | bronze_standardized | silver | gold
  stereotype: fact               # fact | dimension | bridge | snapshot | staging | raw
  grain: one row per unique real-world transaction (transaction_natural_key); cross-file duplicates deduplicated at transform time
  sensitivity: sensitive         # public | synthetic | pii | sensitive
  owner: operator
  update_strategy: merge         # merge | append | snapshot | incremental | view
  refresh_cadence: on_demand     # monthly | on_demand | continuous

# Column-level meta: (on sensitive/key columns)
meta:
  stereotype: foreign_key        # business_key | surrogate_key | foreign_key | measure | degenerate_dimension | attribute | audit
  sensitivity: sensitive
  pii_category: account_number   # none | name | account_number | identifier | location
```

---

## 5. Data Quality Coverage Map

| Layer | Table | Rule | Lakeflow / dbt | Failure Action |
|-------|-------|------|---------------|----------------|
| Bronze raw | `raw_camt053` | File count matches Auto Loader checkpoint (no silent drops) | Lakeflow pipeline metric | Observable via pipeline UI |
| Bronze raw | `canonical_transaction` | `source_schema_version` matches expected namespace URI | dbt test (assert_schema_version_known) | Alert; does not block pipeline |
| Bronze std | `canonical_transaction` | `booking_date` NOT NULL | Lakeflow expect_or_drop | Route to quarantine |
| Bronze std | `canonical_transaction` | `amount > 0` | Lakeflow expect_or_drop | Route to quarantine |
| Bronze std | `canonical_transaction` | `credit_debit_indicator IN ('CRDT','DBIT')` | Lakeflow expect_or_drop | Route to quarantine |
| Bronze std | `canonical_transaction` | `account_iban` NOT NULL | Lakeflow expect_or_drop | Route to quarantine |
| Bronze std | `canonical_transaction` | `source_row_hash` unique | Lakeflow expect_or_drop | Route to quarantine |
| Silver | `dim_account` | `account_iban` unique | dbt test (unique) | dbt build fails |
| Silver | `dim_date` | `date_sk` unique, not_null | dbt test | dbt build fails |
| Silver | `dim_category` | `category_name` unique, not_null | dbt test | dbt build fails |
| Gold | `fact_transaction` | `source_row_hash` unique | dbt test (unique) | dbt build fails |
| Gold | `fact_transaction` | `category_sk` not_null | dbt test (not_null) | dbt build fails |
| Gold | `fact_transaction` | `account_sk` referential integrity | dbt test (relationships) | dbt build fails |
| Gold | `fact_transaction` | `date_sk` referential integrity | dbt test (relationships) | dbt build fails |
| Gold | `fact_transaction` | 100% canonical coverage (SC-003) | dbt test (`assert_fact_transaction_100pct_coverage`) | dbt build fails |
| Error surfaces | `file_error_log` | Any row inserted | Alert (Databricks notification) | Operator notified |
| Error surfaces | `quarantine_transaction` | Record count | dbt test / monitoring query | Observable; does not block |

**`assert_fact_transaction_100pct_coverage` logic** (`dbt/tests/assert_fact_transaction_100pct_coverage.sql`):

```sql
-- Returns rows that are unaccounted for: in canonical, not in quarantine, and not
-- represented in fact by any canonical row sharing the same transaction_natural_key.
-- Cross-file duplicates do NOT trigger this assertion (they share a natural key with a
-- winning fact row). Fails if any canonical row is silently dropped.
SELECT c.source_row_hash
FROM {{ source('bronze', 'canonical_transaction') }} c
WHERE
  -- not in quarantine
  c.source_row_hash NOT IN (
    SELECT source_row_hash FROM {{ source('bronze', 'quarantine_transaction') }}
  )
  -- and not represented in fact (even via a cross-file duplicate)
  AND NOT EXISTS (
    SELECT 1
    FROM {{ ref('fact_transaction') }} f
    JOIN {{ source('bronze', 'canonical_transaction') }} c2
      ON f.source_row_hash = c2.source_row_hash
    WHERE c2.transaction_natural_key = SHA2(
      CONCAT_WS('|', c.account_iban, CAST(c.booking_date AS STRING),
                CAST(c.amount AS STRING), c.credit_debit_indicator,
                COALESCE(c.transaction_ref,''), COALESCE(c.end_to_end_id,'')), 256)
  )
-- Should return 0 rows. Any row returned = untracked data loss.
```

---

## 6. Source Contract Reference

Contract file: `contracts/abn_amro_camt053_v1.0.yaml` (repo root — authoritative runtime location)

This is the single source of truth for the contract. The parser loads it at runtime; CI validates synthetic data against it; DAB bundles it with the deployment. Do not create copies elsewhere. See [`contracts/abn_amro_camt053_v1.0.yaml`](../../contracts/abn_amro_camt053_v1.0.yaml) for the full field-level contract.

**Versioning scheme**: `<bank>_<format>_v<major>.<minor>`
- Minor bump: additive field (optional, not breaking)
- Major bump: breaking change (removed/renamed/retyped required field) → requires ADR

**Namespace → contract version mapping** (data-driven, not hard-coded):

| CAMT.053 Namespace URI | Contract Version |
|------------------------|-----------------|
| `urn:iso:std:iso:20022:tech:xsd:camt.053.001.02` | `abn_amro_camt053_v1.0` |
| `urn:iso:std:iso:20022:tech:xsd:camt.053.001.08` | (future; triggers ADR if detected) |
