# ADR-001: Pipeline Architecture

**Status**: Accepted  
**Date**: 2026-06-14  
**Deciders**: Robin Staunton-Collins

---

## Context

The personal-finance pipeline must ingest ABN AMRO CAMT.053 XML exports from a Databricks Volume, transform them into a Kimball star schema, and make spending data visible on a dashboard. The target compute environment is **Databricks Free Edition**, which has significant constraints:

- No persistent All-Purpose Compute (would exhaust DBU limits quickly)
- Serverless compute for automated workloads (Job Compute not available on Free Edition)

The pipeline must also satisfy SC-011: transactions visible on the dashboard within **5 minutes** of a file being dropped (best-effort target).

---

## Decision

**Use Lakeflow Spark Declarative Pipelines in TRIGGERED mode, driven by a Databricks Workflow with a `file_arrival` trigger on the ingestion Volume path (`min_time_between_triggers_seconds: 60`).**

The trigger fires automatically within seconds of a new CAMT file landing in the Volume. Files dropped within a 60-second window are batched into a single pipeline run; files dropped more than 60 seconds apart each fire their own run. No polling occurs when no new files are present.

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

## SC-011 Latency Budget

| Step | Best-case | Worst-case (cold) |
|------|-----------|-------------------|
| `file_arrival` trigger latency | ~0–5 s | ~5 s |
| Lakeflow pipeline run | 1–2 min | 3–5 min (serverless cold-start) |
| dbt SQL Warehouse run | ~1 min | ~1–2 min |
| **Total** | **2–3 min** | **4–7 min** |

SC-011 is a **best-effort 5-minute target**. Cold-start on Free Edition serverless may reach 5–7 minutes. This is a platform constraint, not a design flaw. The spirit of the requirement — "minutes, not hours" — is satisfied. Document in README.

---

## Alternatives Rejected

| Option | Reason Rejected |
|--------|----------------|
| Continuous DLT pipeline | Requires long-lived All-Purpose Compute; prohibitively expensive on Free Edition |
| 5-minute cron schedule | Polls regardless of file activity; adds up to 5-minute unnecessary latency on every cycle even when no new files exist; wastes compute on empty runs |
| Manual trigger only | Violates FR-018 (automatic processing on file arrival) and SC-011 (no operator action beyond file drop) |
| External orchestrator (Airflow, etc.) | Violates Constitution Principle V (all-on-platform) |
