<!--
SYNC IMPACT REPORT
==================
Version change: 1.1.1 → 1.2.0
Rationale: MINOR amendment — one new principle added (XIV) and one new Operational
Standards section added, derived from AI incident INC-001 (docs/ai-incidents.md).

Added principles:
  XIV. Shell Script Error Observability  [source: docs/ai-incidents.md INC-001]
Added sections:
  Operational Standards — toolchain consistency and infra script specificity rules
Modified principles: none.
Removed principles: none.

Templates requiring updates:
  ✅ .specify/templates/plan-template.md — Constitution Check gate updated (XIV added;
     Toolchain Registry field added; Pre-Tasks Consistency Check gate added; version
     ref bumped to v1.2.0)
  ✅ .specify/templates/spec-template.md — no change required (principle-agnostic)
  ✅ .specify/templates/tasks-template.md — infra script rule added to Notes

Follow-up TODOs: none.
Source: docs/ai-incidents.md (INC-001)

Version change: 1.2.0 → 1.3.0
Rationale: MINOR amendment — one new principle added (XV) and one new Development
Workflow gate added, derived from AI incident INC-003 (docs/ai-incidents.md).

Added principles:
  XV. Spec Re-implementability  [source: docs/ai-incidents.md INC-003]
Added gates:
  Development Workflow — spec re-implementability gate (Substitution Test required before /speckit-plan)
Modified principles: none.
Removed principles: none.

Templates requiring updates:
  ✅ .specify/templates/plan-template.md — no change required
  ✅ .specify/templates/spec-template.md — Substitution Test + granularity guidance
     added to FR section and User Stories section
  ✅ .specify/templates/tasks-template.md — no change required

Follow-up TODOs: none.
Source: docs/ai-incidents.md (INC-003)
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

Target config files (`targets/dev.yml`, `targets/prod.yml`) MUST assign every variable
declared in the root bundle config. Variables that feed into platform-validated fields
(warehouse IDs, endpoint IDs, cluster IDs, policy IDs) MUST NOT use `default: ""` — an
absent default causes `bundle validate` to fail visibly in CI; an empty-string default
silently passes validation and only fails at deploy time with an unhelpful error. Credentials
listed in `.env.example` that correspond to bundle variables MUST be wired into target YMLs
or the setup docs must state the mapping explicitly.

**Rationale**: Two-environment separation (dev → prod) prevents accidental writes to live
data during development and proves Asset Bundle target-awareness, without the overhead of a
staging middle layer that a single operator has no practical use for. The variable completeness
rule was introduced after INC-003 (warehouse_id left empty in dev.yml, passing bundle validate
but failing deploy with a misleading API error).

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

### XIV. Shell Script Error Observability

Shell scripts that provision infrastructure or configure the environment MUST NOT suppress
stderr unconditionally. Every command whose failure would leave the system in a broken or
incomplete state MUST either propagate its exit code or capture and re-emit its error output.
`2>/dev/null` is only acceptable on a specific, named, known-benign failure path (e.g.
suppressing "resource already exists" on a create command) — never as a blanket error
suppressor. A script that always exits 0 regardless of what happened is not a setup script;
it is a log printer.

**Rationale**: Silent failure in provisioning scripts is indistinguishable from success,
causing broken environments that are difficult to diagnose. Introduced following INC-001
(`docs/ai-incidents.md`) where `setup_uc.sh` suppressed all errors and printed "(already
exists)" for every failed command, making the script appear to succeed while creating
nothing.

### XV. Spec Re-implementability

A feature specification MUST pass the **Substitution Test** before proceeding to planning:
given only `spec.md` and `constitution.md`, a different implementer (human or AI) must be
able to reach the same user outcomes using different technical means. Any FR that fails this
test contains an implementation decision — it mandates a specific tool, file format, protocol,
data model style, or artefact type — and MUST be rewritten as a user outcome or moved to
`plan.md`.

Technology names are acceptable in the **Assumptions** section as documented constraints
(e.g. "ABN AMRO CAMT.053 XML is the source format for MVP-1"). They MUST NOT appear in
Functional Requirements or Success Criteria.

**Examples of failing FRs** and their corrections:

| Fails (implementation decision) | Passes (user outcome) |
|---|---|
| "MUST accept CAMT.053 XML files" | "MUST process bank export files placed in the ingestion location without manual intervention" |
| "MUST produce a dimensional data model" | "I can slice spending by category, account, and time period" |
| "MUST include three architectural decision records" | (moves to plan.md / constitution; not a user requirement) |
| "MUST route invalid records to a quarantine store" | "Every input record is either visible in the reports or explicitly flagged with the reason it was rejected" |

A spec that could only be implemented by one specific stack is not a specification — it is an
implementation transcript. The plan, not the spec, is where stack decisions live.

**Feature granularity**: if a spec has more than 2 user stories that each have independent
tests and deliver value without the others, assess whether each story warrants its own spec
rather than sharing one. Tightly coupled stories (one cannot ship without the other) may share
a spec; independently shippable stories should have their own.

**Rationale**: Specs contaminated with technical decisions become stale the moment those
decisions evolve, and they prevent a fresh planner from choosing better approaches. Keeping
specs at the user-outcome level makes them durable historical records and genuine sources of
truth for re-implementation. Introduced following INC-003 (`docs/ai-incidents.md`).

## Operational Standards

### Toolchain Consistency

Every external CLI tool used in scripts, CI, and documentation MUST have a single agreed
install method and version constraint, recorded in the plan's Toolchain Registry before
tasks are generated. The Registry entry is the source of truth — any task, script, or doc
that installs a tool via a different method is a violation. Version constraints MUST be
satisfiable by the specified install method (e.g. `pip install` cannot satisfy a `≥ 0.200`
constraint for a tool whose PyPI package tops out at `0.18.x`).

### Infra Script Specificity

Tasks that produce shell scripts, Makefiles, or CI workflows MUST specify the exact CLI
invocations to be used — not described intent. Version-specific subcommand APIs cannot be
inferred from intent alone; the task description is the only source of truth available to
the implementer.

### Bundle Variable Completeness

Tasks that create environment target files (e.g. `targets/dev.yml`) MUST explicitly enumerate
every variable declared in the parent bundle config (`databricks.yml` or equivalent) and
assign each one. The task description is the only cross-file context an AI implementer has;
omitting a variable from the task spec guarantees it is omitted from the output.

Variables that feed into platform-validated IDs (warehouse, cluster, endpoint, policy) MUST
have no `default:` set in the parent bundle config, not `default: ""`. This ensures
`databricks bundle validate` — which runs in CI — fails loudly on a missing value rather
than passing and deferring the error to deploy time.

Every credential listed in `.env.example` that maps to a bundle variable must be
cross-referenced in the task that creates the corresponding target YML, with the mapping
from env var name to bundle variable name stated explicitly.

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
- **Spec re-implementability gate**: before running `/speckit-plan`, apply the Substitution
  Test (Principle XV) to every FR. Any FR that fails must be rewritten or moved to plan.md.
  The spec is not ready for planning until all FRs describe user outcomes, not technical choices.
- **Constitution Check gate**: every plan MUST pass the Constitution Check before Phase 0;
  violations go in the plan's Complexity Tracking with justification or are removed.
- **Pre-Tasks Consistency Check gate**: before running `/speckit-tasks`, the plan's
  Toolchain Registry MUST be complete and internally consistent (install method satisfies
  version constraint; every tool reference in tasks matches the Registry).
- **speckit-analyze**: run `/speckit-analyze` on `plan.md` before running `/speckit-tasks`
  to surface plan-internal contradictions before they propagate into tasks.
- **ADRs**: significant or breaking decisions require an ADR; contract-breaking changes
  require a version bump alongside the ADR (Principle VII).
- **DQ gate**: no data product merges without DQ coverage demonstrable on synthetic data,
  including fault-injection fixtures (Principle VIII).
- **Environment promotion**: changes flow dev → prod; Asset Bundle targets are
  environment-aware (Principle IX).

## Governance

This constitution supersedes other practices where they conflict. All plans and reviews
MUST verify compliance with these principles; any deviation MUST be justified and recorded
(ADR and/or plan Complexity Tracking).

**Amendment procedure**: amendments are proposed as a Decision Log entry in `design.md` (or
an AI incident entry in `docs/ai-incidents.md` when the amendment arises from a post-hoc
lesson), applied to this file, and accompanied by an ADR when a principle is added, removed,
or materially redefined. Dependent templates (`plan-template.md`, `spec-template.md`,
`tasks-template.md`) MUST be re-checked for alignment on each amendment.

**Versioning policy** (semantic versioning of this document):
- **MAJOR**: backward-incompatible governance/principle removal or redefinition.
- **MINOR**: a new principle or section added, or materially expanded guidance.
- **PATCH**: clarifications, wording, or non-semantic refinements.

**Compliance review**: the Constitution Check in the plan template is the primary
enforcement point; reviewers confirm principle adherence before implementation proceeds.

**Version**: 1.3.0 | **Ratified**: 2026-06-07 | **Last Amended**: 2026-06-28
