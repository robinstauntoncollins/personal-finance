# ADR-002: Schema Evolution Strategy

**Status**: Accepted  
**Date**: 2026-06-14  
**Deciders**: Robin Staunton-Collins

---

## Context

The pipeline ingests ABN AMRO CAMT.053 XML exports validated against a source contract (`contracts/abn_amro_camt053_v1.0.yaml`). ISO 20022 standards evolve; ABN AMRO may change their export format. The pipeline must detect schema drift and provide a safe upgrade path.

---

## Decision

### Contract Versioning Scheme

`<bank>_<format>_v<major>.<minor>`

| Change type | Version bump | ADR required? |
|-------------|-------------|---------------|
| New optional field (additive) | Minor (`v1.0` → `v1.1`) | No |
| Required field renamed, removed, or retyped | Major (`v1.0` → `v2.0`) | **Yes** |

### Namespace → Contract Version Mapping

| CAMT.053 Namespace URI | Contract Version |
|------------------------|-----------------|
| `urn:iso:std:iso:20022:tech:xsd:camt.053.001.02` | `abn_amro_camt053_v1.0` |
| `urn:iso:std:iso:20022:tech:xsd:camt.053.001.08` | TBD — triggers major version ADR if detected |

The parser extracts the namespace URI from the root element and stores it in `canonical_transaction.source_schema_version`. The dbt test `accepted_values` on `source_schema_version` (in `stg_canonical_transaction.yml`) fires a **warn** if an unknown namespace is detected — observable but non-blocking.

### Change Procedure (major version bump)

1. Write a new `contracts/<bank>_<format>_v<major>.0.yaml` alongside the old one
2. Update the parser namespace → contract version mapping in `camt053.py`
3. Update `accepted_values` in `stg_canonical_transaction.yml` to include the new namespace
4. Write a migration ADR documenting the breaking change
5. Deploy to dev and validate against synthetic data generated under the new schema
6. Deploy to prod; old files already in bronze remain readable (parser is versioned)

### Auto Loader Rescued Data

Unexpected fields from schema drift are captured in Auto Loader's `_rescued_data` column in `raw_camt053`. The dbt macro `assert_rescued_data_empty` tests this column in `stg_canonical_transaction` — failures indicate unhandled drift.

---

## Source Contract Location

`contracts/abn_amro_camt053_v1.0.yaml` at the **repository root** is the authoritative runtime location. Do not create copies. The parser loads it at runtime; CI validates it; DAB bundles it with the deployment.

---

## Alternatives Rejected

| Option | Reason Rejected |
|--------|----------------|
| Hard-coded field list in parser | Not version-controlled; requires code change for every schema update |
| JSON Schema instead of YAML contract | Less human-readable; no XPath semantics needed for ISO 20022 |
| Strict schema validation (fail on any drift) | Too fragile; additive fields should be captured, not rejected |
