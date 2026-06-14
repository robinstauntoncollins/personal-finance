# Research: MVP-1 End-to-End Finance Pipeline

**Phase**: 0 | **Date**: 2026-06-13 | **Feature**: 001-mvp1-finance-pipeline

All NEEDS CLARIFICATION items from the Technical Context resolved below.

---

## R-001: Lakeflow Pipeline Trigger Mode on Databricks Free Edition

**Decision**: Use Lakeflow in **TRIGGERED mode** driven by a Databricks Workflow scheduled at a 5-minute interval. Auto Loader maintains a checkpoint so only files new since the last run are processed.

**Rationale**: Continuous pipeline mode keeps a cluster alive permanently, which exhausts Free Edition DBU limits quickly and is not supported with Job Compute (requires All-Purpose Compute). Triggered mode runs to completion on Job Compute and is released; a Workflow schedule at ≤5 minutes satisfies the SC-011 5-minute SLA from file drop to dashboard visibility. Auto Loader in TRIGGERED mode processes only new files per run (checkpoint-aware), so re-triggering is idempotent.

**Alternatives considered**:
- *Continuous DLT mode*: Rejected — requires long-lived All-Purpose Compute; prohibitively expensive on Free Edition.
- *File-arrival Workflow trigger*: Available in paid tiers; not reliable on Free Edition. Schedule-based polling is the safe fallback.
- *Manual trigger only*: Rejected — violates FR-018 (automatic processing) and SC-011 (5-minute SLA).

---

## R-002: OAuth M2M Service Principal on Databricks Free Edition

**Decision**: Attempt **OAuth M2M (client credentials)** service principal for GitHub Actions CI. Document **PAT (Personal Access Token)** as the verified fallback. Verify at implementation time; lock PAT if M2M is unavailable on Free Edition.

**Rationale**: OAuth M2M is the modern, non-personal credential for CI/CD — not tied to a human account, rotatable, auditable. On Free Edition, service principal support exists but M2M OAuth (as opposed to PAT-based service principals) has inconsistent availability. PAT is always available on Free Edition and is acceptable as fallback given the single-operator context.

**Alternatives considered**:
- *Personal Access Token only*: Works but tied to a human account; less portfolio-credible. Document in ADR-003 as fallback with note to upgrade when M2M confirmed available.
- *GitHub OIDC (federated identity)*: Ideal in enterprise; Databricks Free Edition OIDC support is unconfirmed. Evaluate in MVP-2 once platform limits are understood.

**Action at implementation**: Run `databricks service-principals list` in the target Free Edition workspace to confirm SP creation; test M2M token flow before committing to PAT fallback.

---

## R-003: Category Description-Match Implementation in dbt

**Decision**: Store category rules in a **dbt seed** (`seeds/category_rules.csv`) with columns `(category_name, pattern, priority)`. Assign category in `fact_transaction` using a SQL lateral join: for each transaction, find the highest-priority category whose `REGEXP_LIKE(description, pattern)` matches; fall back to `'Uncategorized'` if none match.

**Rationale**: A dbt seed is a first-class, version-controlled artifact — changes are tracked in git, auditable, and testable. The assignment runs entirely in SQL at transform time, which means retroactive re-categorization is automatic: change the seed, run `dbt run`, all historical `fact_transaction` rows get the updated category. No backfill command is needed (satisfies spec clarification Q1).

**Implementation pattern** (in `fact_transaction.sql`):
```sql
LEFT JOIN (
  SELECT pattern, category_name,
         ROW_NUMBER() OVER (PARTITION BY txn_key ORDER BY priority) AS rn
  FROM stg_transactions
  CROSS JOIN {{ ref('category_rules') }}
  WHERE REGEXP_LIKE(description, pattern)
     OR REGEXP_LIKE(remittance_unstructured, pattern)
) matched ON rn = 1
```
Category = `COALESCE(matched.category_name, 'Uncategorized')`.

**Alternatives considered**:
- *Lakeflow-time categorization*: Rejected — would require re-ingesting all raw data to change categories; violates the retroactivity requirement.
- *Python dbt model*: Rejected — more complex, harder to test, no performance benefit at this scale.
- *Regex inside dim_category*: Rejected — conflates dimension attributes with transform logic; harder to snapshot.

---

## R-004: dbt-Databricks Profile Configuration on Free Edition

**Decision**: Use `dbt-databricks` adapter. Profile targets the **SQL Starter Warehouse** (auto-provisioned on Free Edition, serverless-class). Connection uses `http_path` from the SQL warehouse JDBC URL; auth via CLI token (local) or environment variable (CI).

**Key profile settings**:
```yaml
personal_finance:
  target: dev
  outputs:
    dev:
      type: databricks
      host: <workspace-host>
      http_path: /sql/1.0/warehouses/<warehouse-id>
      token: "{{ env_var('DBT_TOKEN') }}"
      catalog: dev_personal_finance
      schema: gold
      threads: 4
    prod:
      catalog: prod_personal_finance
      schema: gold
      # ... rest same
```

**Catalog/schema convention**: Unity Catalog three-level namespace — `<env>_personal_finance.<layer>.<model>`. Layers: `bronze`, `silver`, `gold`. The Lakeflow pipeline writes to `<env>_personal_finance.bronze`; dbt reads from bronze and writes silver/gold.

**Alternatives considered**:
- *Databricks Connect*: For interactive Python sessions; not the right adapter for scheduled dbt runs.
- *Separate Databricks SQL Warehouse per env*: Overkill for single operator; one warehouse shared across dev/prod is sufficient on Free Edition.

---

## R-005: Databricks AI/BI Dashboard in Asset Bundle

**Decision**: Define the dashboard as a **Databricks Lakeview YAML resource** in the Asset Bundle (`resources/dashboard.yml`). Use the `dashboards` resource type introduced in DAB 0.200+. The dashboard definition references the Unity Catalog table `<env>_personal_finance.gold.fact_transaction` and associated dims.

**Rationale**: Code-first dashboards are version-controlled, deployable across dev/prod environments, and satisfy the portfolio CI/CD story. Lakeview YAML is the native DAB format; no external tooling needed.

**Practical note**: The initial dashboard definition should be authored in the Databricks UI (visual editor), then exported as Lakeview YAML using `databricks dashboards get --id <id> > resources/dashboard.yml`. Subsequent changes are made to the YAML and deployed via DAB.

**Alternatives considered**:
- *Manual dashboard (not in DAB)*: Rejected — breaks the "dashboard deployed from git" CI/CD story.
- *Evidence.dev*: Previously considered and parked — breaks all-on-platform constraint (Constitution V).

---

## R-006: Source Row Hash Computation

**Decision**: `source_row_hash = SHA2(CONCAT_WS('|', source_file_name, statement_id, COALESCE(ntry_ref, ''), COALESCE(tx_idx_in_entry, '0')), 256)` computed by the parser at ingest time. `tx_idx_in_entry` is a zero-indexed counter within a single `<Ntry>` element for multi-TxDtls entries.

**Rationale**: The hash must be stable across re-ingestion of the same file. Incorporating `source_file_name + statement_id + ntry_ref + tx_idx` gives a stable, unique key per `TxDtls` row. Using the full row content would change if the schema evolves, breaking idempotency after parser updates. The composite key approach is stable across parser version changes.

**Alternatives considered**:
- *Full row content hash*: Rejected — breaks idempotency across parser version upgrades.
- *CAMT transaction reference only*: Rejected — `NtryRef` is not guaranteed unique across statements/files; `AcctSvcrRef` is more reliable but not always present.
- *UUID at ingest time*: Rejected — not stable across re-ingestion (different UUID each time).

---

## R-007: Quarantine and File Error Store Design

**Decision**: Two distinct error surfaces:
1. **File-level error store** (`<env>_personal_finance.bronze.file_error_log`): for unparseable files (cannot parse XML at all). Columns: `file_name STRING`, `error_reason STRING`, `error_timestamp TIMESTAMP`, `pipeline_run_id STRING`. Written by the Lakeflow pipeline's file-processing task; an alert fires when any row is inserted.
2. **Quarantine table** (`<env>_personal_finance.bronze.quarantine_transaction`): for record-level DQ failures (parseable file, but individual records violate expectations). Columns: full canonical_transaction schema + `failure_reason STRING`, `contract_version STRING`, `quarantined_at TIMESTAMP`. Written by `expect_or_drop` Lakeflow expectations.

**Rationale**: Separating file-level and record-level failures makes the root cause immediately obvious — a file error is a format/encoding problem; a quarantine record is a data quality violation. Both surfaces are queryable with full context.

---

## R-008: Cross-File Transaction Deduplication Strategy

**Decision**: `canonical_transaction` retains all ingested rows with their file-scoped `source_row_hash` (full provenance). `fact_transaction` deduplicates to one row per real-world transaction using `transaction_natural_key = SHA-256(account_iban | booking_date | amount | credit_debit_indicator | COALESCE(ntry_ref,'') | COALESCE(end_to_end_id,''))`. The dedup is a `ROW_NUMBER() OVER (PARTITION BY natural key ORDER BY ingested_at ASC)` window function in `fact_transaction.sql`; the earliest-ingested row wins. `unique_key` for the dbt MERGE is `transaction_natural_key`.

**Rationale**: ABN AMRO allows date-range exports that can overlap (e.g., export Jan–Feb then export Feb–Mar). With a file-scoped hash only, the same underlying transaction from two overlapping files would produce two distinct canonical rows and two fact rows — a silent business duplicate on the dashboard. Deduplicating at the gold layer keeps bronze honest (complete provenance) while presenting a clean business view. The natural key is stable and file-independent; re-running dbt always converges to the same deduplicated state.

**Alternatives considered**:
- *Remove `source_file_name` from `source_row_hash`*: Rejected — deduplicates at the canonical layer, losing the per-file provenance trail. `statement_id` is not guaranteed stable across different export date ranges from ABN AMRO, risking hash collisions on genuinely distinct transactions from different statements.
- *Treat overlapping exports as operator error (document only)*: Rejected — silent business duplicates in a personal finance tool undermine trust in the dashboard numbers.
- *Unique constraint on natural key in canonical*: Rejected — canonical is the bronze-layer record of truth; it should reflect what was actually ingested, not enforce a business dedup rule.

**Natural key caveat**: If two genuinely distinct transactions share the same natural key (same day, same amount, same direction, both with null `ntry_ref` and `end_to_end_id`), one is silently deduplicated. This is an acceptable edge case for a personal account. Extend the formula with `COALESCE(mandate_id,'')` if direct-debit collisions are observed in practice.
