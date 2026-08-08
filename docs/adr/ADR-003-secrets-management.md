# ADR-003: Secrets Management

**Status**: Accepted  
**Date**: 2026-06-14  
**Deciders**: Robin Staunton-Collins

---

## Context

The pipeline accesses Databricks workspaces, SQL Warehouses, and Unity Catalog. The repository is **public** — credentials must never be committed. The operator is the sole user (Constitution IV); there is no multi-user auth layer.

---

## Decision

### Tiered Secrets Strategy

| Tier | Where stored | Used by |
|------|-------------|---------|
| Local dev | `.env` (gitignored, see `.env.example`) | Developer CLI, dbt local runs |
| CI/CD | GitHub Actions repository secrets | `ci.yml`, `deploy.yml` |
| Runtime | Databricks Asset Bundle variable substitution | DAB resources |

**No credential values ever enter the git repository.** Only variable scope/key names are committed (in `.env.example` and DAB YAML).

### GitHub Actions Secret Names

| Secret | Purpose |
|--------|---------|
| `DATABRICKS_HOST` | Workspace URL |
| `DATABRICKS_TOKEN` | Personal Access Token (PAT) — current verified method |
| `DATABRICKS_CLIENT_ID` | OAuth M2M client ID (use when confirmed available on Free Edition) |
| `DATABRICKS_CLIENT_SECRET` | OAuth M2M client secret |
| `DATABRICKS_WAREHOUSE_ID` | SQL Starter Warehouse ID — mapped to `BUNDLE_VAR_warehouse_id` in `deploy.yml`; dev and prod share one warehouse on Free Edition |
| `OPERATOR_EMAIL` | Email for pipeline failure notifications — mapped to `BUNDLE_VAR_operator_email` in `deploy.yml` |

### Authentication Method

**Current**: Personal Access Token (PAT)
- Always available on Databricks Free Edition
- Set as `DATABRICKS_TOKEN` in GitHub Actions secrets
- Acceptable for single-operator use; documented as fallback

**Preferred (upgrade when confirmed available)**: OAuth M2M service principal
- Not tied to a human account; rotatable; auditable
- Requires `databricks service-principals create` to succeed on Free Edition
- To verify: run `databricks service-principals list` in the target workspace
- If available: set `DATABRICKS_CLIENT_ID` + `DATABRICKS_CLIENT_SECRET` in GitHub Actions
- Future: evaluate GitHub OIDC federated identity in MVP-2

### PII Handling

- `counterparty_iban` is tagged `meta.pii_category: account_number` in `fact_transaction.yml`
- Unity Catalog sensitivity tags applied at catalog level
- Synthetic data is fully seeded-generated; no real financial data ever enters the repository
- `.gitignore` excludes `.env`, Databricks auth cache files, and `data/real/`

---

## Alternatives Rejected

| Option | Reason Rejected |
|--------|----------------|
| Hardcoded credentials | Security violation; violates Constitution II |
| Databricks Secrets API in pipeline | Additional complexity; PAT sufficient for single-operator |
| GitHub OIDC (federated identity) | Free Edition OIDC support unconfirmed; evaluate in MVP-2 |
