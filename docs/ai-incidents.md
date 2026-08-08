# AI Failure Incidents

A running log of bugs and errors introduced during AI-assisted development. Each entry records what went wrong, how it was introduced, and what mitigations would have prevented it.

---

## INC-001 — Wrong Databricks CLI installed; setup script silently no-ops

**Date**: 2026-06-17

**What broke**: `scripts/setup_uc.sh` used `databricks unity-catalog catalogs create` (old Python CLI syntax). The new Go CLI (≥ 0.200) does not have the `unity-catalog` prefix — correct form is `databricks catalogs create`. All commands silently failed with "no such command" but the script printed "(already exists)" and exited 0. `docs/setup.md` told the user to `pip install databricks-cli`, which installs the old Python CLI (max 0.18.x), not the new Go CLI required by the project.

**How it was introduced**: A contradiction existed inside `tasks.md` — Primary Dependencies required "Databricks Asset Bundles CLI ≥ 0.200" but T041 specified `pip install databricks-cli` for CI. T043 described `setup_uc.sh` by intent only ("use the CLI to create catalogs") without specifying subcommands. The implementation filled the gap by assuming old-CLI syntax, and the `2>/dev/null || echo "(already exists)"` error-suppression pattern made the failure invisible on first run.

**Where it should have been caught**: Between **plan and implementation**. The plan contained an internal contradiction (CLI version vs. install method) that a plan-to-implementation review should surface. For infrastructure scripts with no automated test coverage, tasks must specify exact CLI invocations — not just intent — because the implementer has no other source of truth for version-specific syntax.

**Mitigations**:
- Tasks for setup/infra scripts should include exact CLI commands, not just described intent
- Cross-task consistency check: assert that the CLI install method and CLI version requirement agree within the same plan
- Never suppress stderr unconditionally in shell scripts; use `2>/dev/null` only on the specific exit-code path, not to swallow all errors
- CI should assert `databricks --version ≥ 0.200` immediately after install to make the contradiction fail fast
- Consider a "toolchain consistency" gate in the constitution or checklist: every tool invocation in scripts, CI, and docs must use the same install method and version

---

## INC-002 — Unverified platform assumptions cause cascading deploy failures

**Date**: 2026-06-17

**What broke**: `databricks bundle deploy --target dev` failed with multiple errors across the pipeline, job, and configuration — all caused by assumptions about Databricks platform behaviour that were wrong for this specific workspace (Free Edition, managed storage, serverless-only):

- Pipeline cluster config: assumed Job Compute was allowed — workspace requires `serverless: true`
- Catalog creation: assumed CLI could create catalogs — managed storage workspaces require UI creation
- `development: ${bundle.target == 'dev'}`: assumed DAB supports conditional expressions — it only accepts plain bools
- `max_retries`: assumed it was a job-level field — it is task-level only
- `workspace.host: ${var.databricks_host}`: assumed variable interpolation was supported — it is not
- `/Workspace/${workspace.file_path}/...`: assumed this prefix was required — it is deprecated
- `datasets`/`pages` inline in dashboard YAML: assumed these were valid DAB fields — dashboard content requires a `.lvdash.json` file
- `--name`, `--catalog-name` flags on CLI create commands: assumed flag-style — all positional args
- `dbt_task` with no environment: assumed warehouse_id was sufficient — serverless environment spec also required
- `DATABRICKS_WAREHOUSE_ID_DEV` bridging to DAB variable: assumed env var names were shared — DAB uses `BUNDLE_VAR_` prefix

**How it was introduced**: The research phase (`research.md`) and plan were written from AI training data and documentation, not from verified behaviour of the actual target environment. Free Edition has specific constraints (serverless-only compute, managed storage, restricted API fields) that differ from the general Databricks documentation. No step in the workflow required these assumptions to be marked as unverified or tested before tasks were written.

**Where it should have been caught**: **Research phase (Phase 0)**, before plan.md was written. A dedicated "Platform Constraints" section in research.md should have listed each assumption about the target platform and required evidence of verification — either from the CLI, the UI, or a test deploy — before proceeding. Instead, all assumptions flowed from Phase 0 into plan.md into tasks.md into implementation without a single one being verified against the real environment.

**Mitigations**:
- Research phase must include an explicit "Platform Constraints" section listing unverified assumptions about the target platform, tier, and version
- Each assumption must be marked as verified (tested against actual environment) or unverified (from docs/training data) before the plan is written
- For cloud-managed platforms, assume that tier-specific constraints (Free vs. paid, serverless vs. classic, managed vs. BYOC storage) will differ from general documentation and must be tested
- Plan template should include an Assumptions Register alongside the Toolchain Registry — a table of platform-specific assumptions with verified/unverified status
- A pre-tasks gate should block task generation if any assumption in the Assumptions Register is still unverified

---

## INC-003 — Spec contaminated with implementation details; cannot re-implement from spec.md alone

**Date**: 2026-06-21

**What broke**: `specs/001-mvp1-finance-pipeline/spec.md` does not serve its intended function as a stable, re-implementable requirements record. Functional Requirements contain implementation decisions — specific file formats (CAMT.053 XML), specific artefact types (three ADRs), and data modelling choices (dimensional data model, quarantine store) — that belong in plan.md. The spec also has 5 user stories, several of which (US2, US4, US5) are independently deliverable and would have been better served by their own separate specs. Consequences:

- A fresh AI given only spec.md + constitution.md would make different technical choices (different file formats, different architecture) because those choices are embedded as FRs rather than recorded as decisions in plan.md. The spec is not re-implementable.
- The spec evolved during implementation (the trigger changed from cron to `file_arrival`; the latency expectation changed) but spec.md was not updated — so the spec became both technically prescriptive and factually stale simultaneously.
- Running `/speckit-plan` again from this spec.md would produce a plan locked to CAMT.053, ADRs, and dimensional modelling by the FRs — not because those are user needs but because they leaked in as language from the original description.

**How it was introduced**:
1. The user's input description was inherently technical ("CAMT.053 XML", "Databricks Free Edition", "dimensional model") and `/speckit-specify` transcribed that language directly into FRs rather than translating it to user-facing outcomes.
2. The spec template's quality checklist includes "No implementation details (languages, frameworks, APIs)" but this item has no concrete examples of pass vs. fail; the AI self-validated and passed without actually removing the technical details.
3. No constitution principle required specs to be tech-agnostic or re-implementable, so there was no authoritative rule to override the user's technical framing.
4. There was no guidance on when to split a large feature (5 user stories) into multiple smaller specs — the entire MVP was treated as one spec by default.

**Where it should have been caught**: At **spec write time**, when the AI fills in the FRs. The existing checklist item "No implementation details" should have flagged FR-001 ("CAMT.053 XML files"), FR-008 ("dimensional data model"), FR-012 ("three architectural decision records"), and FR-016 ("rescued data in a designated field"). It did not, because the checklist item provides no test or examples to distinguish a user need from an implementation decision.

**Mitigations**:
- Add a constitution principle (XV) requiring specs to pass the Substitution Test: given spec.md + constitution.md, a fresh AI must be able to reach the same user outcomes via different technical means. Any FR that mandates a specific tool, format, or artefact fails the test and must be rewritten or moved to plan.md. Technology names in the Assumptions section are acceptable as documented constraints; technology names in FRs are not.
- Add the Substitution Test with concrete pass/fail examples to the FR section of the spec template, so it is present in the AI's context when writing FRs.
- Add feature granularity guidance to the spec template: if more than 2 user stories are independently deliverable (each has its own independent test and delivers standalone value), assess whether each story should be its own spec. Tightly coupled stories (one cannot ship without the other) may share a spec; independently shippable stories should not.
- Workflow convention: when `/speckit-specify` receives a description containing technology names, translate them to user-facing outcomes in the FRs. Record the technology as an Assumption ("ABN AMRO CAMT.053 XML is the source format for MVP-1") not as a requirement ("the system MUST accept CAMT.053 XML").
- On implementation decision drift (trigger type change, latency expectation change): if a decision recorded in spec.md's Clarifications section changes during implementation, update it immediately — the Clarifications section is the only part of spec.md that legitimately captures technical decisions, and it should be current.

**Relationship to INC-002**: Both incidents share a root cause — the AI transcribes the user's input language directly into design artifacts rather than translating it to the appropriate level of abstraction. INC-002: platform capability assumptions → plan without verification. INC-003: technology names in user description → FRs without translation.

---

## INC-004 — Asset Bundle root nested in a subdirectory; CI, deploy workflows, and local invocation all silently required a `cd` that was never actually done

**Date**: 2026-08-08

**What broke**: `databricks.yml` (the DAB bundle root) lived at `databricks/databricks.yml`. The Databricks CLI resolves the bundle root by searching the current working directory and its ancestors only — never descendants. `.github/workflows/ci.yml`'s `bundle-validate` job and both jobs in `deploy.yml` ran `databricks bundle validate`/`deploy` directly after `actions/checkout@v4`, with no `working-directory: databricks/` and no `DATABRICKS_BUNDLE_ROOT` override — every one of these CI/CD steps would have failed with "unable to locate bundle root: databricks.yml not found" the moment it ran with real secrets configured. Locally, `docs/setup.md` instructed running deploy commands "from the `databricks/` directory," papering over the same defect with a workflow instruction rather than fixing it structurally.

**How it was introduced**: The bundle config was scaffolded under `databricks/` (T010) to mirror the top-level `pipeline/`, `dbt/`, `data/` directory convention, without verifying that the Databricks CLI's bundle-root discovery supports a nested config file. CI and deploy workflow YAML (T041/T042) were written from intent ("run `databricks bundle validate --target dev`") without a paired check for "does this need a working directory first" — the same class of gap INC-002 already named (unverified platform/CLI assumption), recurring here on a new surface (CI YAML working-directory / CLI config discovery) rather than the ones INC-002 covered.

**Where it should have been caught**: At the moment T010 nested `databricks.yml` under `databricks/` rather than the repo root — validating from `databricks/` itself (a natural first check) passes and masks the defect; only validating from the repo root (where CI actually runs, and where a user naturally starts) surfaces it.

**Mitigations**:
- Moved `databricks.yml` to the repo root; `databricks/` now holds only `resources/`, `targets/`, and `notebooks/`, referenced via `include: [databricks/resources/..., databricks/targets/...]` — a structural fix, not a per-command workaround.
- `sync.paths` updated from `../pipeline`-style siblings-of-`databricks/` to `pipeline`, `contracts`, `dbt`, `data/schemas`, `databricks`; verified via `bundle validate --output json` that `file:` library paths inside `databricks/resources/pipeline.yml` resolve relative to the resource file's own location, not the bundle root, so they needed no change.
- `Makefile` targets no longer `cd databricks`; CI/deploy YAML already ran from the repo root and now work without modification.
- Added a local, gitignored `.databricks/bundle/dev/variable-overrides.json` so `databricks bundle deploy` with zero flags and zero env vars deploys to `dev` — verified end-to-end with `bundle validate` in a shell with no `BUNDLE_VAR_*` set.
- General mitigation: for any CLI tool whose config-file discovery is directory-sensitive, verify config-file placement against the tool's actual search behaviour tested from the exact working directory CI/automation will use — not just from a convenient developer working directory.

---

## Workflow Recommendations

Changes to the speckit artifacts and workflow to catch this class of error before implementation.

### [INC-001] Plan template — add a Toolchain Registry

The current `Primary Dependencies` field in Technical Context is freeform prose. This allows version constraints and install methods to exist in different parts of the plan without being compared. Replace it with a structured table:

```
| Tool | Install method | Version constraint | Verify command |
|------|---------------|-------------------|----------------|
| databricks CLI | curl install.sh | ≥ 0.200 | databricks --version |
```

Every task that references an external CLI tool must be traceable to a row in this table. The install method in the table is the single source of truth — if a task says `pip install X` but the table says `curl | sh`, that is a visible contradiction rather than a buried one.

### [INC-001] Plan template — add a pre-tasks consistency prompt

Add an explicit instruction at the end of the plan template, before tasks are written:

> Before generating tasks, verify: (1) every tool in the Toolchain Registry has the same install method in every task that references it; (2) no task installs a tool via a method that cannot satisfy the version constraint in the Registry.

This makes the consistency check a required step rather than an implied one. At the moment there is no prompt in the workflow that asks the AI to look back at what it has already written before generating tasks.

### [INC-001] Tasks template — add a rule for infra scripts

The tasks template says "include exact file paths" but says nothing about command specificity for shell scripts and CI YAML. Add a rule:

> Tasks that produce shell scripts, Makefiles, or CI workflows must include the exact CLI invocations to be used — not described intent. AI has no reliable way to infer version-specific subcommand APIs from intent alone; the task description is the only source of truth.

This is the most direct fix for INC-001. T043 said "use the CLI to create catalogs." If it had said "use `databricks catalogs create --name` (Go CLI, ≥ 0.200)", the wrong syntax could not have been generated.

### [INC-001] Workflow — run speckit-analyze between plan and tasks, not only after

`speckit-analyze` currently runs after task generation as a post-hoc consistency check. Running it — or a lightweight version — between plan and tasks would catch plan-internal contradictions (like version vs. install method) before they are baked into 40+ tasks. The artifact to add the contradiction check to is the plan, not the tasks, because that is where the contradiction lives.

### [INC-002] Research template — add a Platform Constraints section

The research phase currently produces free-form findings. Add a mandatory structured section:

```
## Platform Constraints

| Assumption | Source | Status | Evidence |
|---|---|---|---|
| Free Edition allows Job Compute for pipelines | docs | ❌ WRONG | serverless: true required |
| CLI can create catalogs on managed storage | docs | ❌ WRONG | UI required |
| DAB supports conditional expressions in fields | training | ❌ WRONG | plain values only |
```

Every row must reach **verified** status (tested against the actual environment) before `speckit-plan` runs. Rows sourced from "docs" or "training" without a live test are unverified by definition. The research phase ends when the table has no unverified rows.

### [INC-002] Plan template — add an Assumptions Register

Alongside the Toolchain Registry, add an Assumptions Register for platform-specific behaviours that the plan depends on:

```
## Assumptions Register

| Assumption | Tier/Version | Verified | How verified |
|---|---|---|---|
| Serverless compute available | Free Edition | yes | bundle deploy test |
| dbt_task accepts warehouse_id without cluster | Free Edition | yes | deploy attempt |
```

Any assumption that cannot be verified before planning must be flagged as a risk, with a fallback approach documented. The Pre-Tasks Consistency Check gate should include: "all assumptions in the Assumptions Register are verified or have a documented fallback."

### [INC-001] Constitution — add a shell script error-observability principle

The current constitution has no principle covering how setup and operational scripts must behave. Add one along the lines of:

> Shell scripts that provision infrastructure or configure the environment must not suppress stderr unconditionally. Every command whose failure would leave the system in a broken state must either propagate its exit code or capture and re-emit its error output. A script that always exits 0 is not a setup script — it is a log printer.

This is the principle that would have made the `2>/dev/null || echo "(already exists)"` pattern a constitution violation rather than just a bad habit.

### [INC-003] Constitution — add a Spec Re-implementability principle

The current constitution has no principle requiring specs to be technology-agnostic or re-implementable. Add one that defines the Substitution Test:

> A spec.md MUST pass the Substitution Test: given only spec.md and constitution.md, a different implementer (human or AI) must be able to reach the same user outcomes using different technical means. Any FR that mandates a specific tool, file format, protocol, or artefact type fails the test. Technology names belong in the Assumptions section as documented constraints, not in FRs as requirements.

This would have made FR-001 ("CAMT.053 XML files"), FR-008 ("dimensional data model"), and FR-012 ("three ADRs") visible as constitution violations before plan.md was written.

### [INC-003] Spec template — add the Substitution Test to FR section comments

The current FR section comment says "fill out with the right functional requirements" but gives no test for what "right" means. Add the Substitution Test with concrete pass/fail examples:

> For each FR: ask "could this be satisfied by a different tool, format, or architecture?" If YES, the FR is a user need — keep it. If NO, it contains an implementation decision — rewrite it or move it to plan.md.

Concrete examples should contrast FRs that failed MVP-1 against their corrected equivalents:
- ❌ "MUST accept CAMT.053 XML files" → ✅ "MUST process bank export files placed in the ingestion location without manual intervention"
- ❌ "MUST produce a dimensional data model" → ✅ "I can slice spending by category, account, and time period"
- ❌ "MUST include three architectural decision records" → ✅ (moves entirely to plan.md / constitution)

### [INC-003] Spec template — add feature granularity guidance to User Stories section

The current user stories comment says each story should be independently testable — but it does not say that independently testable stories should each be their own spec. Add guidance:

> If more than 2 user stories are independently deliverable (each has a standalone independent test and delivers value without the others), assess whether each story warrants its own spec. Tightly coupled stories (one cannot be demonstrated without the other) may share a spec; independently shippable stories should not. A spec covering 5 user stories is a signal to decompose.

This would have triggered a decomposition check for MVP-1 (US2, US4, US5 all had standalone independent tests and could ship independently of each other).

---

## Implemented Customizations

Tracks which recommendations above have been applied to the actual speckit templates. When a recommendation is implemented, record the file changed and a one-line summary of what was added. This is the diff between standard speckit and this project's version — useful for bootstrapping custom templates in future projects.

| Recommendation | Status | File | Change summary |
|---|---|---|---|
| Plan template: Toolchain Registry table | done | `.specify/templates/plan-template.md` | Added structured Toolchain Registry table (tool/install/version/verify) above `Primary Dependencies` |
| Plan template: pre-tasks consistency prompt | done | `.specify/templates/plan-template.md` | Added `Pre-Tasks Consistency Check` gate section at end of template with 4 explicit checks |
| Tasks template: exact CLI invocations for infra scripts | done | `.specify/templates/tasks-template.md` | Added infra script rule to Notes section requiring exact CLI commands and Toolchain Registry cross-reference |
| Workflow: speckit-analyze before tasks not only after | convention | workflow convention | Not a template change — run `/speckit-analyze` on plan.md before `/speckit-tasks`, not just post-generation |
| Research template: Platform Constraints section | pending | `.specify/templates/` research phase guidance | Add structured table of platform assumptions with verified/unverified status; research phase cannot close until all rows verified |
| Plan template: Assumptions Register | pending | `.specify/templates/plan-template.md` | Add Assumptions Register table alongside Toolchain Registry; Pre-Tasks gate blocks if any assumption is unverified without a fallback |
| Constitution: shell script error-observability principle | done | `.specify/memory/constitution.md` | Added Principle XIV (Shell Script Error Observability) and Operational Standards section; synced from master branch v1.1.1 (principles I–XIII already populated there); bumped to v1.2.0 |
| Constitution: spec re-implementability principle | done | `.specify/memory/constitution.md` | Added Principle XV (Spec Re-implementability) with Substitution Test definition; added spec re-implementability gate to Development Workflow section; bumped to v1.3.0 |
| Spec template: Substitution Test in FR comments | done | `.specify/templates/spec-template.md` | Added Substitution Test with pass/fail examples to FR section; added feature granularity guidance to User Stories section |
