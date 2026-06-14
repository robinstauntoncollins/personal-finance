<!--
SYNC IMPACT REPORT
==================
Version change: 1.0.0 → 1.1.0
Rationale: MINOR amendment — one new principle added and two existing principles
materially expanded, from decisions encoded in design.md §10.4 (MDDE: infuse
philosophy, not product) and §10.5 (self-describing models / meta: convention).

Added principles:
  XIII. Scoped to Purpose (No Speculative Generality)  [source: §10.4]
Modified principles:
  V.  All-on-Platform, Coherently — added "reuse platform capabilities; do not
      rebuild what the platform provides" clause [source: §10.4]
  VI. Metadata-Driven — added "self-describing models" clause: every model/column
      carries a description + structured meta: block [source: §10.5]
Removed principles: none.
Added/removed sections: none.

Initial ratification (v1.0.0, 2026-06-07) defined principles I–XII from
design.md §1, §2, §4, §5, §8, §10.1–10.3.

Templates requiring updates:
  ✅ .specify/templates/plan-template.md — Constitution Check gate updated (XIII added; V/VI reworded; version ref bumped)
  ✅ .specify/templates/spec-template.md — no change required (principle-agnostic)
  ✅ .specify/templates/tasks-template.md — no change required (principle-agnostic)
  ⚠ .specify/templates/commands/ — directory not present; nothing to update

Follow-up TODOs: none.
Source: .specify/memory/design.md (§1, §2, §4, §5, §8, §10.1–10.5)
-->

# Personal Finance Data Platform Constitution

This constitution holds the durable, cross-cutting rules that govern every feature, spec,
plan, and implementation in this project. Feature-level and scope decisions live in
`.specify/memory/design.md` and flow into specs; the rules below constrain all of them.

## Core Principles

### I. Dual Mandate

Every design and implementation decision MUST serve both project goals — a family-finance
utility AND a public data-engineering portfolio piece — weighted equally. Neither goal may
be sacrificed for the other: a choice that improves day-to-day utility but undermines
portfolio credibility (or vice versa) MUST be reworked or explicitly justified in an ADR.

**Rationale**: The project exists for both reasons at once; drift toward either pole alone
degrades the whole.

### II. Data Privacy & Public/Private Split

Real financial data, credentials, and PII MUST never enter the public repository. Only
code, configuration, schemas, documentation, and synthetic data are public. No secret
*value* is ever committed to git — the repo references secret scope/key *names* only. Any
synthetic sample data MUST be generated from scratch, never anonymized from real exports.

**Rationale**: A public portfolio repo built on real finances is only safe if the
public/private boundary is absolute and leak-proof by construction.

### III. Reproducible by Strangers

The public repo MUST run end-to-end on Databricks Free Edition with zero of the
maintainer's secrets — a stranger cloning it uses committed synthetic data and their own
Databricks login. Any feature that cannot be demonstrated this way MUST provide a synthetic
path that can.

**Rationale**: A portfolio piece that only the author can run proves nothing; reproducibility
is the proof.

### IV. Single Operator, Owner-as-Data

The system has a single operator: no multi-user UX and no authentication/authorization
layer. "Owner" is a generic data label, never a domain entity — the system MUST have no
concept of "wife", "spouse", "family member", or any named relationship.

**Rationale**: Keeps the system generic and reusable by anyone cloning it, and defers all
auth/multi-tenant complexity indefinitely.

### V. All-on-Platform, Coherently

Databricks Free Edition is the platform; the system MUST NOT depend on external
infrastructure or separately-hosted services. Tooling MUST be chosen for coherence with the
platform, not added as cargo-culted bolt-ons. Home-lab portability is an explicit non-goal.
Platform-native capabilities MUST be reused (Unity Catalog lineage/tags, dbt
`manifest`/docs) rather than rebuilt — the system MUST NOT reimplement what the platform
already provides.

**Rationale**: A single coherent platform story is both operationally simpler and a stronger
portfolio signal than a pile of disconnected tools; rebuilding platform features is wasted
effort that reads as cargo-culting in reverse.

### VI. Metadata-Driven

Banks, parsers, categorization rules, FI/RE assumptions, and budgets MUST live in metadata
(tables or repo YAML), not hard-coded in logic. Extending the system MUST be achievable by
adding data (a row or a file), not by editing core code.

Beyond configuration-as-data, the analytical model MUST be **self-describing**: every model
and column carries a description and a structured `meta:` block (e.g. stereotype, grain,
domain, sensitivity), so the model is queryable *as* metadata — the basis for AI/MCP
exploration and governance tagging. No model ships without complete metadata.

**Rationale**: Configuration-as-data scales, is auditable, and demonstrates a mature
data-platform design over imperative special-casing; self-describing models make the system
explorable by humans and AI and are the substrate for the metadata-query showcase.

### VII. Contracts, Idempotency & Schema Evolution

Every pipeline component MUST be safely re-runnable (idempotent). Data contracts MUST be
enforced — Lakeflow at the bronze-standardized layer, dbt on silver/gold. Layering follows
permissive-raw → strict-standardized → contracted-models. A breaking change to any contract
MUST require an explicit version bump AND an ADR; raw stays permissive so data is never lost
and is reprocessable.

**Rationale**: Re-runnability and enforced contracts are what make a pipeline trustworthy;
deliberate, documented evolution prevents silent breakage.

### VIII. Data Quality at Every Layer

Layered data quality is mandatory: Lakeflow expectations at bronze, dbt tests plus
Elementary at silver/gold. No data product ships without DQ coverage, and DQ claims MUST be
demonstrable on committed (synthetic) data, including deliberately-broken fixtures.

**Rationale**: DQ that is only asserted, not exercised, is not DQ; coverage at every layer
catches problems where they originate.

### IX. Environment Separation & Unity Catalog Governance

Separate `dev` and `prod` Unity Catalog catalogs MUST exist from day one. A staging
environment is explicitly omitted — single-operator reality makes the staging hop theatre
rather than a genuine safety gate. Unity Catalog is the metadata backbone — lineage, tags
(PII / sensitivity / domain), owners, and glossary are first-class, not afterthoughts.

**Rationale**: Two-environment separation (dev → prod) prevents accidental writes to live
data during development and proves Asset Bundle target-awareness, without the overhead of a
staging middle layer that a single operator has no practical use for.

### X. Documentation & Spec-Driven Development as Deliverables

Documentation (README, ADRs, data-model docs) is a first-class deliverable, not an
afterthought. Significant decisions MUST be recorded as ADRs. The spec-kit / AI-assisted
workflow MUST be preserved (`.specify/` kept in the repo) and deliberately showcased.

**Rationale**: For this project the *way* it was built is part of what it demonstrates;
losing that history forfeits half the portfolio value.

### XI. Internationalization Defaults

The system MUST be multi-currency aware: facts are stored in original currency AND EUR
(converted at the transaction-date FX rate), default EUR. The locale override — decimal
separator `,` and date format `YYYY-MM-DD` — MUST be respected explicitly by parsers and
formatters, never auto-derived from country. Tax and jurisdiction logic follows "build for
one, design for many": parameterized by country, NL implemented first.

**Rationale**: Currency, locale, and jurisdiction assumptions are easy to hard-code and
expensive to unwind; making them explicit keeps the system honest and extensible.

### XII. Kimball Dimensional Modelling

The analytical model MUST follow Kimball dimensional modelling — fact and dimension tables
in star schemas. Departures (e.g. alternative modelling styles for a specific concern) MUST
be justified in an ADR.

**Rationale**: A consistent, well-understood dimensional model is the right fit for this
analytical workload and keeps the warehouse legible.

### XIII. Scoped to Purpose (No Speculative Generality)

This system is a personal-finance analytics platform, not a generic framework. Every feature
MUST serve the dual mandate (Principle I). Generic-tool ambitions that do not — multi-platform
code generation, alternative modelling paradigms, or custom engines for capabilities the
platform already provides — MUST be rejected or spun out to a separate project. Valuable
external practices are adopted as *philosophy*, never rebuilt as *product* inside this repo.

**Rationale**: Both ambition and AI amplify scope; an explicit boundary keeps MVPs
deliverable and the project coherent, and disciplined scope is itself a portfolio signal.

## Technology & Platform Constraints

The following stack is locked (see `design.md` §5 for rationale and the Decision Log). These
are the canonical implementations of Principles V and XII and MUST NOT be substituted without
an ADR and a constitution amendment where a principle is affected:

- **Platform**: Databricks Free Edition (Unity Catalog managed).
- **Ingestion**: Lakeflow Spark Declarative Pipelines + Auto Loader (`cloudFiles`); plugin
  parser per `(bank, format)`; files land in a Databricks Volume.
- **Transformation / modelling**: dbt, Kimball dimensional.
- **Data quality**: Lakeflow expectations (bronze) + dbt tests + Elementary (silver/gold).
- **Orchestration / IaC**: Databricks Workflows + Databricks Asset Bundles.
- **Serving**: Databricks AI/BI Dashboards (analytical) + Databricks Apps / Streamlit
  (interactive simulation).
- **Secrets**: tiered by execution context — Databricks Secrets (runtime), GitHub Actions
  secrets + OAuth service principal (CI), CLI OAuth U2M + direnv/`.env` (local).

## Development Workflow & Quality Gates

- **Spec-driven flow**: features proceed through `/speckit.specify` → `/speckit.plan` →
  `/speckit.tasks` → `/speckit.implement`, with `design.md` as upstream design input.
- **Constitution Check gate**: every plan MUST pass the Constitution Check before Phase 0;
  violations go in the plan's Complexity Tracking with justification or are removed.
- **ADRs**: significant or breaking decisions require an ADR; contract-breaking changes
  require a version bump alongside the ADR (Principle VII).
- **DQ gate**: no data product merges without DQ coverage demonstrable on synthetic data,
  including fault-injection fixtures (Principle VIII).
- **Environment promotion**: changes flow dev → staging → prod; Asset Bundle targets are
  environment-aware (Principle IX).

## Governance

This constitution supersedes other practices where they conflict. All plans and reviews
MUST verify compliance with these principles; any deviation MUST be justified and recorded
(ADR and/or plan Complexity Tracking).

**Amendment procedure**: amendments are proposed as a Decision Log entry in `design.md`,
applied to this file, and accompanied by an ADR when a principle is added, removed, or
materially redefined. Dependent templates (`plan-template.md`, `spec-template.md`,
`tasks-template.md`) MUST be re-checked for alignment on each amendment.

**Versioning policy** (semantic versioning of this document):
- **MAJOR**: backward-incompatible governance/principle removal or redefinition.
- **MINOR**: a new principle or section added, or materially expanded guidance.
- **PATCH**: clarifications, wording, or non-semantic refinements.

**Compliance review**: the Constitution Check in the plan template is the primary
enforcement point; reviewers confirm principle adherence before implementation proceeds.

**Version**: 1.1.1 | **Ratified**: 2026-06-07 | **Last Amended**: 2026-06-13
