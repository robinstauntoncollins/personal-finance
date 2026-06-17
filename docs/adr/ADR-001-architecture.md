# ADR-001: Pipeline Architecture

**Status**: Accepted  
**Date**: 2026-06-14  
**Deciders**: Robin Staunton-Collins

---

## Context

The personal-finance pipeline must ingest ABN AMRO CAMT.053 XML exports from a Databricks Volume, transform them into a Kimball star schema, and make spending data visible on a dashboard. The target compute environment is **Databricks Free Edition**, which has significant constraints:

- No persistent All-Purpose Compute (would exhaust DBU limits quickly)
- Job Compute only for automated workloads
- No file-arrival Workflow triggers (paid tier feature)

The pipeline must also satisfy SC-011: transactions visible on the dashboard within **5 minutes** of a file being dropped (best-effort target).

---

## Decision

**Use Lakeflow Spark Declarative Pipelines in TRIGGERED mode, driven by a Databricks Workflow on a 5-minute cron schedule.**

The Workflow task DAG:
1. `task-ingest` — pipeline_task → Lakeflow pipeline (TRIGGERED, processes new files only via Auto Loader checkpoint)
2. `task-transform` — dbt_task → `dbt run` (staging → silver → gold), depends on task-ingest
3. `task-check-errors` — notebook_task → queries `file_error_log`, fails if parse errors found, depends on task-transform

---

## Architecture Diagram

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
        F[bronze.canonical_transaction\nMERGE on source_row_hash]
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
    B -->|5-min Workflow trigger| C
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

## SC-011 Latency Budget

| Step | Best-case | Worst-case (cold) |
|------|-----------|-------------------|
| Schedule wait | 0–5 min | 5 min |
| Lakeflow pipeline run | 1–2 min | 3–5 min (cold cluster start) |
| dbt SQL Warehouse run | ~1 min | ~1–2 min |
| **Total** | **2–8 min** | **7–12 min** |

SC-011 is a **best-effort 5-minute target**. Cold-start on Free Edition Job Compute may reach 7–12 minutes. This is a platform constraint, not a design flaw. The spirit of the requirement — "minutes, not hours" — is satisfied. Document in README.

---

## Alternatives Rejected

| Option | Reason Rejected |
|--------|----------------|
| Continuous DLT pipeline | Requires long-lived All-Purpose Compute; prohibitively expensive on Free Edition |
| File-arrival Workflow trigger | Available in paid tiers only; unreliable on Free Edition |
| Manual trigger only | Violates FR-018 (automatic processing) and SC-011 |
| External orchestrator (Airflow, etc.) | Violates Constitution V (all-on-platform) |
