# Implementation Plan: [FEATURE]

**Branch**: `[###-feature-name]` | **Date**: [DATE] | **Spec**: [link]

**Input**: Feature specification from `/specs/[###-feature-name]/spec.md`

**Note**: This template is filled in by the `/speckit-plan` command. See `.specify/templates/plan-template.md` for the execution workflow.

## Summary

[Extract from feature spec: primary requirement + technical approach from research]

## Technical Context

<!--
  ACTION REQUIRED: Replace the content in this section with the technical details
  for the project. The structure here is presented in advisory capacity to guide
  the iteration process.
-->

**Language/Version**: [e.g., Python 3.11, Swift 5.9, Rust 1.75 or NEEDS CLARIFICATION]

**Toolchain Registry**: External CLI tools and system dependencies used in scripts, CI, and
docs. This table is the single source of truth — every task that references a tool must use
the install method and version recorded here. The install method must be capable of
satisfying the version constraint (e.g. `pip install` cannot satisfy `≥ 0.200` for a tool
whose PyPI package tops out at `0.18.x`).

| Tool | Install method | Version constraint | Verify command |
|------|---------------|-------------------|----------------|
| [e.g., databricks CLI] | [e.g., curl install.sh — NOT pip] | [e.g., ≥ 0.200] | [e.g., databricks --version] |

**Primary Dependencies**: [Python packages and libraries, e.g., FastAPI, UIKit, LLVM or NEEDS CLARIFICATION]

**Storage**: [if applicable, e.g., PostgreSQL, CoreData, files or N/A]

**Testing**: [e.g., pytest, XCTest, cargo test or NEEDS CLARIFICATION]

**Target Platform**: [e.g., Linux server, iOS 15+, WASM or NEEDS CLARIFICATION]

**Project Type**: [e.g., library/cli/web-service/mobile-app/compiler/desktop-app or NEEDS CLARIFICATION]

**Performance Goals**: [domain-specific, e.g., 1000 req/s, 10k lines/sec, 60 fps or NEEDS CLARIFICATION]

**Constraints**: [domain-specific, e.g., <200ms p95, <100MB memory, offline-capable or NEEDS CLARIFICATION]

**Scale/Scope**: [domain-specific, e.g., 10k users, 1M LOC, 50 screens or NEEDS CLARIFICATION]

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

Confirm the plan complies with each principle in `.specify/memory/constitution.md` (v1.2.0).
Mark PASS / N/A / VIOLATION; every VIOLATION needs a row in Complexity Tracking.

- [ ] **I. Dual Mandate** — serves both family-finance utility and portfolio credibility.
- [ ] **II. Data Privacy / Public-Private Split** — no real data, credentials, PII, or
      secret values committed; secrets referenced by scope/key name only.
- [ ] **III. Reproducible by Strangers** — runs on Databricks Free Edition with zero
      maintainer secrets, using committed synthetic data.
- [ ] **IV. Single Operator, Owner-as-Data** — no multi-user/auth; no named-relationship
      domain entities.
- [ ] **V. All-on-Platform, Coherently** — no external infra; tooling coherent with the
      locked stack (or ADR'd); reuse UC/dbt capabilities, don't rebuild them.
- [ ] **VI. Metadata-Driven** — banks/parsers/rules/assumptions/budgets in metadata, not
      hard-coded; models self-describing (every model/column has description + `meta:`).
- [ ] **VII. Contracts, Idempotency & Schema Evolution** — components idempotent; contracts
      enforced; breaking change = version bump + ADR.
- [ ] **VIII. Data Quality at Every Layer** — Lakeflow expectations + dbt tests/Elementary;
      DQ demonstrable on synthetic + fault fixtures.
- [ ] **IX. Environment Separation & UC Governance** — dev/prod catalogs (no staging); UC
      lineage/tags/owners/glossary respected.
- [ ] **X. Documentation & Spec-Driven Development** — docs/ADRs are deliverables;
      `.specify/` preserved.
- [ ] **XI. Internationalization Defaults** — original + EUR currency; locale (`,`,
      `YYYY-MM-DD`) explicit; tax parameterized by country.
- [ ] **XII. Kimball Dimensional Modelling** — star schemas (or ADR'd departure).
- [ ] **XIII. Scoped to Purpose** — serves the dual mandate; no generic-framework /
      speculative-generality scope creep.
- [ ] **XIV. Shell Script Error Observability** — no unconditional stderr suppression in
      provisioning scripts; every failing command propagates its exit code or re-emits
      its error output.

## Project Structure

### Documentation (this feature)

```text
specs/[###-feature]/
├── plan.md              # This file (/speckit-plan command output)
├── research.md          # Phase 0 output (/speckit-plan command)
├── data-model.md        # Phase 1 output (/speckit-plan command)
├── quickstart.md        # Phase 1 output (/speckit-plan command)
├── contracts/           # Phase 1 output (/speckit-plan command)
└── tasks.md             # Phase 2 output (/speckit-tasks command - NOT created by /speckit-plan)
```

### Source Code (repository root)
<!--
  ACTION REQUIRED: Replace the placeholder tree below with the concrete layout
  for this feature. Delete unused options and expand the chosen structure with
  real paths (e.g., apps/admin, packages/something). The delivered plan must
  not include Option labels.
-->

```text
# [REMOVE IF UNUSED] Option 1: Single project (DEFAULT)
src/
├── models/
├── services/
├── cli/
└── lib/

tests/
├── contract/
├── integration/
└── unit/

# [REMOVE IF UNUSED] Option 2: Web application (when "frontend" + "backend" detected)
backend/
├── src/
│   ├── models/
│   ├── services/
│   └── api/
└── tests/

frontend/
├── src/
│   ├── components/
│   ├── pages/
│   └── services/
└── tests/

# [REMOVE IF UNUSED] Option 3: Mobile + API (when "iOS/Android" detected)
api/
└── [same as backend above]

ios/ or android/
└── [platform-specific structure: feature modules, UI flows, platform tests]
```

**Structure Decision**: [Document the selected structure and reference the real
directories captured above]

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| [e.g., 4th project] | [current need] | [why 3 projects insufficient] |
| [e.g., Repository pattern] | [specific problem] | [why direct DB access insufficient] |

## Pre-Tasks Consistency Check

> **GATE: Complete before running `/speckit-tasks`.**

Before generating tasks, verify:

1. **Toolchain Registry is complete** — every external CLI tool referenced anywhere in this
   plan has a row in the Toolchain Registry with install method, version constraint, and
   verify command filled in.
2. **Install methods satisfy version constraints** — no task or CI step installs a tool via
   a method that cannot satisfy the version constraint in the Registry (e.g. `pip install X`
   cannot satisfy `≥ 0.200` if the PyPI package tops out at `0.18.x`).
3. **Infra script tasks specify exact commands** — any task that will produce a shell script,
   Makefile, or CI workflow includes the exact CLI invocations to be used, not described
   intent. Version-specific subcommand APIs must be explicit.
4. **No tool appears in tasks under a different name or install path** than its Registry
   entry.
