---
status: draft
last_updated: 2026-06-13 (session 3)
---

# Personal Finance Project — Design Notes

Working design document, maintained collaboratively. Spec-kit slash commands (`/speckit.specify`, `/speckit.plan`, etc.) can pick this up later as input. Sections evolve as we work through decisions.

Legend:
- ✅ **Decided** — settled, encode into specs
- 🟡 **Tentative** — leaning a direction, has open concerns to resolve before locking
- ❓ **Open** — needs discussion
- 🚧 **Parked** — out of scope for now but noted

---

## 0. Working State — Resume Here

Quick-start for the next design session. (Maintained as a pointer index — detail lives in the sections referenced.)

**Last worked: 2026-06-13.** Trimmed MVP-1 to a strict tracer-bullet scope (see Decision Log 2026-06-13). Cut: `dim_owner`/`bridge_account_owner`, `fact_account_balance_snapshot` + Option-C cross-check, Elementary, fault-injection fixtures, manual reclassification path, ADR-004, `docs/instructions` stubs — all moved to MVP-2. Previous session (2026-06-07): resolved Q2/Q18/Q19, Q5 (PSD2 hard out-of-scope), ratified constitution v1.0.0→v1.1.0, decided MDDE = infuse philosophy (§10.4), designed canonical schema + `meta:` convention (§10.5).

**→ MVP-1 design is essentially complete.** Remaining §7 questions (15/16/17/20) are all later-MVP. **Next step: run spec-kit** — `/speckit.specify` for MVP-1, then `/speckit.plan` (which produces `data-model.md` = the exhaustive typed canonical/star schema + CAMT XPath mapping).

**Open questions remaining (§7):**
| # | Topic | Flavour |
|---|---|---|
| 15 | What-if engine: separate Streamlit layer vs. scenarios-as-data in dbt | meatier; pairs with 16 |
| 16 | Simulation granularity — monthly / yearly / both | pairs with 15 |
| 17 | Tax-engine parameterization shape (NL-first settled; engine shape not) | meatier |
| 20 | How explicitly to showcase the spec-kit / AI workflow | narrative |

**Carried caveats / TODOs (not yet closed — need attention when build starts):**
- **ADR files don't exist yet.** ADR-001 (architecture), ADR-002 (schema evolution), ADR-003 (secrets, lightweight) are MVP-1 deliverables but unwritten — repo is still just the spec-kit template. ADR-004 (MDDE adoption strategy) moved to MVP-2.
- **Verify OAuth M2M service-principal support on Databricks Free Edition** (else lock PAT fallback for CI) — §10.2.
- **Exhaustive typed canonical schema + CAMT XPath mapping** is intentionally deferred to `data-model.md` (produced by `/speckit.plan`); design-level decisions + `meta:` shape are settled in §10.5.
- **Reprocess-from-raw / backfill ergonomics** — design alongside the idempotency (#3) detailed design — §10.1.
- `last_updated` frontmatter was stale once (caught 2026-06-07) — remember to bump it.

**Working ritual** (how this doc is maintained): pick an open Q from §7 → bring a concrete proposal + recommendations, surface only genuine forks → on resolution, encode the decision into its home section, strike the Q through in §7 with a `— **resolved**:` pointer, append dated rows to the §9 Decision Log, and put fleshed-out cross-cutting designs under §10. Bump `last_updated`.

---

## 1. Vision & Purpose

**Dual mandate** (✅): every design decision must respect both goals.

1. **Family finance utility** — Robin and his wife's day-to-day tool. Understand the financial situation, spot where to make changes, plan ahead (including FI/RE), and answer "what-if" questions ("can we afford a second child?", "what's left after X?").
2. **Public data-engineering portfolio** — published on personal GitHub for prospective employers. Showcases DE craft (modelling, orchestration, DQ, monitoring, docs) *and* modern workflow (spec-driven development with spec-kit, AI agents, skills).

**Implication — public/private split** (✅): real financial data must never enter the public repo. Code, configs, schemas, docs, and synthetic/anonymized sample data are public. Real data, credentials, and PII live outside the repo (local disk, encrypted store, or private home-lab).

**MVP framing** (✅): MVP = parse bank transaction exports → clean → Kimball dimensional model → support analysis, aggregation, summaries, visualizations. Everything else (FI/RE, what-if, budgets, property, mortgage, taxes) layers on top of that foundation.

---

## 2. Users & Use Cases

**Operator model** (✅): single operator. The person running the tool is "the user." No multi-user UX, no auth layer, no dashboard sharing.

**Owner model** (✅): account ownership is a **data concept, not a domain concept**. The system has no notion of "wife," "spouse," "family member," etc. — only an Owner dimension. An account can have one or more owners; an owner is just a label (e.g. "person_a", "person_b"). This keeps the project generic and reusable for anyone cloning it (solo, couple, family, housemates).

**Implication for exports**: how files arrive in the Databricks Volume is **out of scope** for the system. The operator handles collection out-of-band (other owners may share their exports via whatever means works). The pipeline only cares that files land in the watched location.

**Hosting** (✅): Databricks Free Edition (cloud). Home-lab portability was considered and explicitly downgraded to a non-goal in favor of the Databricks portfolio story — see Decision Log 2026-06-06.

### Use cases

**Core analysis**
- See spending breakdown by category, account, person, time period
- Track grocery (and other category) spend over time → lifestyle inflation alerts
- Compare actuals vs. budgets, overall and per category
- Net worth over time (assets − liabilities)
- Savings rate (yearly, monthly) vs. goal
- Tag-based expense aggregation across categories (e.g. all "child" expenses: school + clothes + healthcare + …)

**Categorization**
- General + specific category hierarchy
- Add new categories easily
- Reclassify past transactions
- Rule-based auto-classification: "if description contains X → category Y"

**FI/RE tracking**
- Inputs: current age, target FI number, assumed return rate, assumed withdrawal rate, investment/retirement balances over time, net-worth goals (e.g. €10k / €50k / €100k milestones)
- Derived: current net worth, savings rate (monthly/yearly), FI percentage (share of current spending covered by portfolio returns), progress vs. milestones
- Visualizations: net income vs. expenses; savings rate over time vs. goal; running FI %

**Scenario / what-if simulation**
- "Can we afford child #2?" — model added expenses + reduced income, project net-worth trajectory
- "Pay extra on mortgage vs. invest the difference?" — compare scenarios
- General mechanism for: change assumptions → re-project

**Multi-account, multi-person**
- Robin + wife
- Multiple banks / providers
- Heterogeneous export formats expected

**Asset & liability tracking**
- Investment / retirement balances entered manually over time
- Property (house/apartment) valuation if purchased
- Mortgage: principal paid down, interest, remaining balance, prepayment scenarios

**Taxes**
- European tax rules for the user's current country (❓ which country?)
- Need to think about how tax model is parameterized so it's not hard-coded to one jurisdiction

---

## 3. Scope

### MVP-1 (first runnable slice) (✅)

**Principle**: prove the architecture end-to-end with minimal feature surface. Hardest-first (CAMT.053 XML) so architecture problems surface while still cheap to fix. Subsequent MVPs add feature breadth on a working foundation.

**In MVP-1:**
1. **One bank, one format**: ABN AMRO CAMT.053 only
2. **One owner, individual accounts only** — no joint, no savings buckets, no multi-owner
3. **End-to-end pipeline**: Volume → Lakeflow (Auto Loader + plugin parser + expectations) → bronze raw → bronze standardized → dbt silver/gold
4. **Minimal Kimball star**: `fact_transaction`, `dim_account`, `dim_date`, `dim_category` — current-state only, no SCDs; single hardcoded owner (no `dim_owner`/`bridge_account_owner` until MVP-2)
5. **Flat categorization**: simple list of categories (no hierarchy), description-match rules (manual reclassification path → MVP-2)
6. **One dashboard**: spending by category over time
7. **DQ proof**: ≥1 Lakeflow expectation per bronze table, ≥1 dbt test per silver/gold model (Elementary → MVP-2)
8. **CI/CD proof**: Databricks Asset Bundle deploying pipeline + dashboard from git
9. **Synthetic data**: seeded Python generator + committed sample demo set (CAMT.053; runnable by strangers; fault-injection fixtures → MVP-2) — see §10.3
10. **README + ADRs** — ADR-001 (architecture overview), ADR-002 (schema evolution), ADR-003 (secrets management — lightweight) (ADR-004 MDDE strategy → MVP-2)
11. **MDDE conventions (lightweight)** — metadata discipline (every dbt model/column has a description + defined minimal `meta:` shape); module-boundary doc + directory layout; one Mermaid architecture diagram in ADR-001. See §10.4. (`docs/instructions` stubs + entity-YAML template + `docs/adr` skeleton → MVP-2) *(Cheap-now insurance against costly retrofit; conventions only — MDDE tooling is deferred.)*

**MVP-2 (DQ hardening + ownership + balance modelling + MCP):**
- `dim_owner` + `bridge_account_owner` — ownership modelling layer (one owner hardcoded in MVP-1; bridge design already locked in §7/Q21)
- `fact_account_balance_snapshot` + derived running-balance model + Option-C balance cross-check DQ test (canonical_balance extraction added to the parser at this point; see §10.1/§10.5)
- **Elementary wired up** — anomaly detection + monitoring UI (needs run history from a live pipeline to be meaningful)
- **Fault-injection fixtures** — deliberately broken CAMT.053 files proving quarantine / `_rescued_data` rescue / balance cross-check error paths (see §10.3)
- **Manual reclassification path** — mechanism to override auto-assigned category on a transaction
- **ADR-004** (MDDE adoption strategy — infuse not build; see §10.4)
- `docs/instructions/{core,platform}` + entity-YAML template + `docs/adr` skeleton (see §10.4)
- **MCP server over metadata** (Claude queries `manifest.json` + source contracts + UC) — MVP-2 headline; see §10.4

**Deferred beyond MVP-2:**
- **AI-as-feature** (LLM doc/business-description + glossary/metric generation) — MVP-3+, own ADR; see §10.4
- dbt-docs HTML site + richer Mermaid/lineage diagrams — ungated, additive anytime
- Other banks (mBank PL, AIB IE) + CSV parsers
- Joint accounts, multi-owner, savings-bucket goals
- Multi-currency (MVP-1 is EUR-only)
- Investment tracking (Meesman) + manual investment snapshots
- Budgets + budget-vs-actual + lifestyle-inflation alerts
- FI/RE metrics + dashboards
- What-if simulation Streamlit app
- Tax modelling
- Property + mortgage
- SCDs on category dim
- Category hierarchy

Each MVP slice is independently demonstrable and an incremental portfolio update.

### In scope overall (full vision)
- Bank transaction ingestion + cleaning + Kimball model
- Categorization (hierarchy + rules + manual reclassification)
- Budgets + actuals reporting
- Lifestyle-inflation tracking
- Net worth + savings rate
- FI/RE metrics + visualizations
- Tag-based expense aggregation
- What-if simulation engine
- Multi-account / multi-person / multi-bank
- Investment-value-over-time tracking (manual entry)
- Property tracking (future, if purchased)
- Mortgage tracking + prepayment-vs-invest analysis
- Tax modelling (parameterized by country)
- Visualization layer
- Production-grade DQ, monitoring, schema-evolution handling
- Strong documentation

### Out of scope / 🚧 parked
- Real-time / streaming
- Mobile app
- Multi-tenant / multi-user UX
- Receipt OCR
- Auto-trading / portfolio rebalancing
- **PSD2 / Open Banking / live bank API integration** (TrueLayer, GoCardless, Plaid EU) — **hard out-of-scope, indefinitely**. Manual export → Volume is the permanent ingestion model. Killed (not parked) because a live integration needs real credentials/regulated access that breaks the zero-secrets runnable-by-strangers story, and manual export already covers the monthly-cadence need. See Decision Log 2026-06-07. (If ever reopened, the plugin architecture's "new ingestion family" seam means it'd be additive, not a rewrite.)

---

## 4. Data Sources

### Bank / transactional sources (✅)

| Provider     | Country | Owner          | Format priority           | Status |
|--------------|---------|----------------|---------------------------|--------|
| ABN AMRO     | NL      | individual × 2 + joint + multiple savings "buckets" | CAMT.053 (XML) preferred; CSV fallback | ✅ in MVP |
| mBank        | PL      | individual (TBD which owners) | CSV (personal accounts typically; MT940 sometimes); CAMT.053 unlikely outside business banking | ✅ in MVP |
| Millennium Bank | PL   | future         | CSV likely                | 🚧 future |
| AIB          | IE      | individual (TBD which owners) | CSV (only format for personal accounts AFAIK) | ✅ in MVP |

**Account discovery (✅)**: account dimension is populated **by the ingestion layer**, not by user configuration. Parsers extract IBAN, account name, account type from exports. The user does **not** enumerate accounts upfront. Goal/purpose metadata for savings buckets (e.g. "emergency fund") is overlaid on top of discovered accounts as user-supplied metadata.

### Non-bank financial sources

| Source                              | Type             | Frequency          | Status |
|-------------------------------------|------------------|--------------------|--------|
| **Meesman** (investment platform)   | Different data model — holdings, transactions (buy/sell/dividend), NAV. Not bank-transaction shape. | Likely periodic statements; format TBD (often PDF or limited CSV) | 🟡 in scope but **separate ingestion family** — defer to FI/RE layer, not MVP-1 |
| Pension portals (PFZW/ABP/ZUS etc.) | Annual statements | Yearly | 🚧 later |
| Property valuation                  | Manual / external | Periodic            | 🚧 only when applicable |
| Mortgage statements                 | Manual / file     | Monthly             | 🚧 only when applicable |
| Tax rules                           | Reference data, parameterized by country | Static/yearly | ❓ implementation TBD |
| FX rates (for multi-currency)       | API or static reference | Daily / on-demand | ❓ source TBD (likely ECB reference rates — free, official) |

**Currency** (✅): default EUR. System must be multi-currency aware (other European currencies possible — notably PLN if Poland comes into play). All facts denominated in original currency *and* EUR (converted at transaction date FX rate).

**Jurisdiction** (✅):
- **Primary: Netherlands** — tax engine and FI/RE math built for NL first. Includes Box-3 wealth tax, AOW, pillar 1/2/3 pension structure, mortgage interest deduction (hypotheekrenteaftrek).
- **Future: Poland** — known second jurisdiction. Tax engine designed as parameterized (country-keyed) so a second country can be added without redesign. Not implemented day one.
- **Principle**: build for one, design for many. Do not attempt a generic European tax engine on day one.

**Locale (user override)** (✅): not following NL system defaults.
- Decimal separator: `,` (comma)
- Date format: `YYYY-MM-DD` (ISO 8601)
- Recorded explicitly because this is a *user preference*, not a locale derivation — input parsers and output formatters must respect this, not auto-derive from country.

---

## 5. Tech Stack

### Decided (from user, with notes where I want to verify before locking)
| Layer            | Choice                  | Status | Notes / concerns to revisit |
|------------------|-------------------------|--------|-----------------------------|
| Transformation / modelling | **dbt**         | ✅ | Excellent fit. Portfolio-credible. |
| Data modelling style | **Kimball dimensional** | ✅ | Good fit for financial analytical workload. |
| Orchestration    | **Databricks Workflows + Databricks Asset Bundles (DAB)** | ✅ | Coherent with Databricks platform commitment; Asset Bundles give IaC-style declarative job definitions checked into git — strong modern-Databricks signal; no external infra to host. Airflow/Dagster ruled out: would defeat Free Edition story (needs separate hosting) and bolt-on signal reads as cargo-culted vs. coherent platform story. |
| Warehouse / platform | **Databricks (Free Edition)** | ✅ | Portfolio signal; pairs with user's existing PySpark experience; Free Edition keeps the repo runnable by anyone cloning it. Trade-off acknowledged: harder to relocate to home-lab later (see Decision Log). Known constraint: Free Edition imposes limits on Lakeflow pipelines — MVP must fit within them. |
| Ingestion framework | **Lakeflow Spark Declarative Pipelines** (formerly DLT) — with **Auto Loader (`cloudFiles`)** for file discovery | ✅ | Flagship modern-Databricks ETL framework; declarative pipeline definitions; Auto Loader handles incremental file ingestion + schema evolution. Available on Free Edition (with limits). |
| Data quality (bronze / ingestion) | **Lakeflow expectations** (`@dlt.expect`, `expect_or_drop`, `expect_or_fail`) | ✅ | Declarative metadata-driven DQ inside the same pipeline definition. Replaces standalone DQX — coherent single-framework bronze story. |
| Data quality (silver / gold / output) | **dbt tests + Elementary** | ✅ | YAML-declarative tests on transformed models; Elementary adds anomaly detection, freshness, schema-change alerts, web UI. Modern dbt-ecosystem signal. |
| Ingestion language | **PySpark inside Lakeflow Python pipelines** | ✅ | Pipeline definitions are Python; user-familiar; pairs with plugin parser architecture. |
| Ingestion format priority | **CAMT.053 (XML, ISO 20022) preferred; per-bank CSV fallback** | ✅ | CAMT.053 demonstrates real bank-data-engineering skill; CSV fallback covers banks/fintechs that don't offer it (mBank, AIB, Meesman, etc.). |
| Ingestion architecture | **Plugin / strategy pattern — one parser class per `(bank, format)`**, called from Lakeflow pipeline tasks | ✅ | SOLID, modular, separation of concerns. Adding a new bank = adding a new subclass implementing a common parser interface. Pipeline structure is stable; parsers slot in. |
| File drop location | **Databricks Volume** (Unity Catalog managed) | ✅ | Manual upload to start; Auto Loader watches the Volume. PSD2 / API ingestion **out of scope (permanent)** — see §3 + Decision Log. |
| Ingestion cadence | **Monthly (configurable)** | ✅ | Matches manual-export reality; cadence is a config knob on the Lakeflow pipeline trigger, not hard-coded. |

### Visualization & serving (✅)
| Need                 | Choice                                                       | Notes |
|----------------------|--------------------------------------------------------------|-------|
| **A. Analytical dashboards** (refresh-and-view: net worth, savings rate, FI %, category trends, budget vs actual, lifestyle-inflation) | **Databricks AI/BI Dashboards** (native) | Platform-coherent; no separate hosting; AI-assisted authoring |
| **B. Interactive simulation** (what-if: child #2, mortgage-vs-invest, retirement projection, scenario comparison) | **Databricks Apps — Streamlit** | Designed for state-driven inputs; runs inside the workspace; same auth/data access |

Evidence.dev considered for portfolio polish, parked — would break the all-on-platform story.

### Candidates / undecided
| Layer                | Candidates                                                   | Status |
|----------------------|--------------------------------------------------------------|--------|
| Secrets management   | **Tiered by execution context** — Databricks Secrets (runtime) + GitHub Actions secrets w/ OAuth service principal (CI) + CLI OAuth U2M & direnv/`.env` (local) | ✅ resolved — see §10.2 |

### Constraints worth remembering
- Cloud-hosted on Databricks Free Edition. Home-lab is a non-goal.
- Must look credible as a DE portfolio piece — modern, well-chosen, not cargo-culted.
- Documentation is a deliverable, not an afterthought.
- All choices must work with anonymized/synthetic data so a stranger cloning the repo can sign up for Databricks Free Edition and run it end-to-end.

---

## 6. Cross-Cutting Concerns

- **Public/private data split** — repo layout, gitignore strategy, secrets, sample data generation. Design owed.
- **Synthetic/sample data** — for the public repo to be runnable end-to-end with fake-but-realistic data. **Design now concrete in §10.3** (synthesize-from-scratch; seeded Jinja2 generator + committed sample + fault fixtures; XSD + contract validated in CI).
- **Currency handling** — multi-currency facts, FX rate dimension, when to convert. Design owed.
- **Schema evolution** — bank export formats will drift; new accounts arrive. "Professional way" promised — **design now concrete in §10.1** (permissive raw → strict canonical → dbt contracts; quarantine-on-breaking-drift; checked-in source contracts; → ADR-002).
- **Production-level monitoring** — needs scope: pipeline health, data freshness, DQ failures, run history. Tooling TBD.
- **Documentation strategy** — README, architecture diagram, ADRs, data model docs (dbt docs?), runbook. Design owed.
- **AI / agentic workflow showcase** — how to make the use of spec-kit, skills, and agents itself a visible deliverable (e.g. preserve `.specify/` history, include ADRs written from agent sessions, document the workflow in the README).

---

## 7. Open Questions

Numbered for reference. Resolved items move into the relevant section above and into the Decision Log.

**Scope & users**
1. ~~Wife access~~ — **resolved**: single-operator system; owner is a data concept, not a domain concept; no second-user UX.
2. ~~What does "professional schema evolution" mean concretely~~ — **resolved**: *both*, via two mechanisms that meet at the bronze-standardized boundary — inbound bank-side drift (detect + never-lose + deliberate resolution) and internal warehouse-side change (versioned, intentional breaking changes). Full design in §10.1; → ADR-002.
3. ~~Which European country~~ — **resolved**: NL primary, PL future; user-overridden locale (`,` / `YYYY-MM-DD`); tax engine parameterized.

**Ingestion**
4. ~~Bank export formats~~ — **resolved**: CAMT.053 preferred (ABN AMRO NL), CSV fallback (mBank PL, AIB IE, fintechs). Plugin parser architecture; account auto-discovery from exports; manual upload to Databricks Volume; monthly configurable cadence.
5. ~~PSD2 / Open Banking (TrueLayer, GoCardless, Plaid Europe) — ruled out for MVP, or "maybe later"?~~ — **resolved**: **hard out-of-scope, indefinitely**. Manual export → Volume is the permanent ingestion model; killed not parked (breaks zero-secrets public-repo story; manual export suffices). Plugin architecture would make it additive if ever reopened. See §3 + Decision Log.
6. ~~Wife's data flow~~ — **resolved**: out of scope. System is owner-agnostic; file arrival mechanism is the operator's problem outside the tool.

**Tech-stack discussions to resolve**
7. ~~DQX feasibility~~ — **resolved**: layered DQ (DQX at bronze + dbt tests + Elementary at silver/gold).
8. ~~Airflow vs. Dagster~~ — **resolved**: neither — Databricks Workflows + Asset Bundles instead. Coherent with platform; no external host needed.
9. ~~Warehouse choice~~ — **resolved**: Databricks Free Edition.
10. ~~Visualization~~ — **resolved**: Databricks AI/BI Dashboards for analytical views; Databricks Apps (Streamlit) for interactive simulation. Evidence.dev parked.
11. ~~Ingestion library~~ — **resolved**: Lakeflow Spark Declarative Pipelines (formerly DLT) + Auto Loader, with plugin parsers slotted in as pipeline tasks. Standalone `dlt` Python library not a fit (designed for API ingestion, not landed files).

**Modelling**
12. ~~Account balance modelling~~ — **resolved**: Option C — `fact_account_balance_snapshot` from CAMT `<ClsgBal>` + derived `running_balance` dbt model + cross-check dbt test.
13. ~~Categorization SCD direction~~ — **resolved**: SCD Type 1 ("corrected" wins). Reclassifying / renaming changes history. Rule audit log via dbt snapshot of `dim_categorization_rule`. Reclassification event log deferred to MVP-2+.
14. ~~Non-transactional assets & liabilities~~ — **resolved**: separate dims per concept. `dim_account` (bank/savings only) + `fact_account_balance_snapshot`. Plus: `dim_investment_holding` + `fact_holding_snapshot` (units, NAV, market value); `dim_property` + `fact_property_valuation`; `dim_liability` + `fact_liability_balance`. Net worth gold model = UNION across snapshot facts → roll up by (period, owner). Built incrementally per MVP slice; MVP-1 is `dim_account` only.
21. ~~Account ownership modelling~~ — **resolved**: `bridge_account_owner` (many-to-many), **no allocation column**. Joint accounts = two bridge rows. Per-person views attribute joint accounts 100% to each owner (joint account appears in both persons' views at full value); family-level views dedupe by account to avoid double-counting. This is a UX convention, not a schema feature.
22. ~~Savings buckets / goals~~ — **direction set, build deferred**: single `dim_goal` with `type` discriminator (`bucket` / `milestone`), `priority` and `status` fields, `bridge_account_goal` for bucket-type goals (no allocation column — matches ownership convention), milestone progress derived from net-worth model. Build deferred to MVP slice where savings buckets are introduced.

**Simulation**
15. Is the what-if engine a separate layer (e.g. Python/Streamlit on top of the warehouse), or do we model scenarios as data inside dbt?
16. Granularity of simulation — month-by-month projection? Yearly? Both?

**Taxes**
17. ~~Which country's tax rules are needed first? How parameterizable do we want this — generic engine, or hard-code one country and refactor later?~~ — **resolved**: **NL first; parameterized, not hard-coded**. Tax logic is keyed by country (e.g. `country_code = 'NL'`); adding a second country is inserting a new config set, not refactoring the engine. Consistent with Constitution XI (build for one, design for many) and VI (metadata-driven). Out of scope for MVP-1; lands in a dedicated tax-engine MVP slice.

**Cross-cutting**
18. ~~Secrets management approach~~ — **resolved**: small secret surface (no bank creds — manual upload); **tiered by execution context** — Databricks Secrets (runtime), GitHub Actions secrets + OAuth service principal M2M (CI), CLI OAuth U2M + direnv/`.env` gitignored (local); no secret value ever in git; cloners bring their own. Full design §10.2; → ADR-003.
19. ~~How do we generate synthetic data realistic enough to demo on a public repo~~ — **resolved**: **synthesize from scratch** (not anonymize real data); seeded Python generator (Faker) rendering CAMT.053 via **Jinja2 templates**, validated against XSD + the `abn_amro_camt053_v1.0` contract in CI; **commit generator + a generated sample demo set + fault-injection fixtures**; balances generated coherently so the Option-C cross-check passes. Full design §10.3.
20. How explicitly do we want to document/showcase the AI-assisted spec-kit workflow as part of the portfolio story?

---

## 8. Advanced DE Practices (Design Goals)

This project is **explicitly intended as a showcase of advanced data-management/engineering practices** — even where lighter-weight options would suffice for personal-scale data. Goals below are first-class design constraints, not "nice to haves."

Each goal carries an MVP-1 indication:
- **D** = drives MVP-1 design (must be considered now, even if full feature ships later)
- **F** = direction set, full build in a future MVP slice
- **N** = aspirational / narrative-only in MVP-1

### Committed goals

| # | Goal | MVP-1 | One-line shape |
|---|---|---|---|
| 1 | **Metadata-driven data platform** | D | Bank configs, parsers, categorization rules, FI/RE assumptions, budgets, business rules all live in metadata tables (or YAML in repo) — not hard-coded. Adding a bank or rule = inserting a row, not editing code. |
| 2 | **Schema evolution strategy** | D | Concrete pattern (permissive bronze raw, strict bronze standardized, strict silver/gold via dbt contracts) written up as ADR. Auto Loader `rescuedDataColumn` for unknown fields. |
| 3 | **Idempotency contract** | D | Every pipeline component re-runnable safely. Bronze MERGE keyed on file+row hash, dbt models `unique_key`-based. Documented per component. |
| 4 | **dbt Semantic Layer (MetricFlow)** | F | Single definition of `savings_rate`, `net_worth`, `category_spend`, etc. — consumed from dashboards + Streamlit + Elementary anomaly detection. |
| 5 | **Unity Catalog as metadata backbone** | D | Lineage (native), glossary, tags (PII / sensitivity / domain), owners, comments. Defined catalog/schema convention from day 1. |
| 6 | **Data contracts** | D | dbt model contracts on silver/gold; Lakeflow schema contracts on bronze standardized layer. Breaking change requires explicit version bump + ADR. |
| 7 | **Environment separation** | D | `dev` + `prod` Unity Catalog catalogs from day 1. Staging omitted — single-operator reality makes it theatre. Asset Bundles target-aware. |
| 8 | **Operability trio**: reconciliation + SLOs + cost monitoring | F | Source-vs-processed reconciliation per ingestion run; declared freshness/completeness SLOs per data product; DBU consumption tracked and reported. |
| 9 | **Spec-driven development as showcased artifact** | D | `.specify/` directory preserved in repo; README section on the spec-kit workflow; ADRs cross-reference spec docs; deliberately make the AI-assisted workflow itself visible. |

### Deferred (acknowledged, not MVP-1)

| Goal | Note |
|---|---|
| LLM-powered transaction classification | Was a candidate; user explicitly removed from MVP-1. Will land as a post-MVP enhancement with its own ADR. |
| GDPR right-to-erasure flow | Interesting modelling problem; documented as future ADR. |
| Accumulating snapshot facts (mortgage lifecycle) | Built when mortgage tracking lands. |
| Activity Schema written-up comparison to Kimball | Optional portfolio essay, not code. |
| Conversational analytics over gold (Databricks Genie) | Trial late, document findings. |

### Explicitly dropped (overkill for showcase value)

Data mesh (single domain), reverse ETL (no operational consumer), streaming, commercial observability platforms (Elementary covers it).

---

## 9. Decision Log

Append-only record of decisions, each with date and one-line rationale.

| Date       | Decision                                                                | Rationale |
|------------|-------------------------------------------------------------------------|-----------|
| 2026-06-06 | Single-operator system; home-lab as possible later host                 | User confirmed; defers multi-tenancy/auth complexity |
| 2026-06-06 | Dual mandate: family-finance utility + public DE portfolio piece        | User confirmed; both goals weighted equally |
| 2026-06-06 | Public/private split — real data never in repo                          | Direct consequence of public portfolio + real finances |
| 2026-06-06 | MVP = parse exports → Kimball model → analyze/visualize                 | User-defined MVP boundary |
| 2026-06-06 | Default currency EUR; system multi-currency aware                       | User is in Europe; future transactions may be in other European currencies |
| 2026-06-06 | dbt for transformation/modelling                                        | User choice; strong fit, portfolio-credible |
| 2026-06-06 | Kimball dimensional modelling                                           | User choice; well-suited to analytical workload |
| 2026-06-06 | Orchestration: **Databricks Workflows + Databricks Asset Bundles**      | Coherent with platform; declarative IaC-style job definitions in git; no external orchestrator to host on Free Edition |
| 2026-06-06 | Warehouse / platform: **Databricks Free Edition**                       | Portfolio signal + pairs with user's PySpark/DQX experience; Free Edition keeps repo runnable for others |
| 2026-06-06 | DQ architecture: **layered** — Lakeflow expectations at bronze, dbt tests + Elementary at silver/gold | Single bronze framework; coherent with Lakeflow choice; dbt + Elementary remains the modern story at model-output layer |
| 2026-06-06 | Ingestion framework: **Lakeflow Spark Declarative Pipelines** (formerly DLT) + Auto Loader | Flagship Databricks ETL framework; declarative; available on Free Edition with limits; replaces standalone PySpark + DQX approach |
| 2026-06-06 | **DQX dropped** from stack                                              | Lakeflow expectations cover bronze DQ in the same framework; avoids two-DQ-tool awkwardness; user confirmed DQX-on-CV not required |
| 2026-06-06 | Viz layer split by need: **AI/BI Dashboards** (analytical) + **Databricks Apps / Streamlit** (interactive simulation) | Right tool per job; both on platform; preserves Free Edition runnable-by-strangers story |
| 2026-06-07 | **MVP-1 cut signed off** — one bank (ABN CAMT.053), one owner, no joint/buckets, flat categories, one dashboard, end-to-end DQ + CI/CD proof | Prove the architecture works end-to-end before broadening features; hardest-first (CAMT XML) surfaces architecture problems early |
| 2026-06-07 | Balance modelling: **C — snapshot + derived running + DQ cross-check** | Uses CAMT `<ClsgBal>` as authoritative truth; derived running balance enables time-series viz; cross-check at statement boundaries proves data completeness — portfolio-strong DQ signal |
| 2026-06-07 | Categorization: **SCD Type 1 / "corrected"** — reclassifying changes history retroactively | Matches user intent (fix everywhere); correct engineering choice for personal-finance use case, not a shortcut |
| 2026-06-07 | Rule audit log via **dbt snapshot of `dim_categorization_rule`** included in MVP-1 | Trivially cheap (5 lines of dbt config); useful for "why did my reports change" forensics |
| 2026-06-07 | Account ↔ owner: **bridge table, no allocation column**                 | User pushback on allocation; joint accounts = two bridge rows; per-person views show joint accounts 100% to each owner (convention); family view dedupes |
| 2026-06-07 | MVP-1 viewing: family-level only; per-person views deferred                | Matches user's stated near-term need; bridge already supports per-person filtering when those views are built |
| 2026-06-07 | Goals: **single `dim_goal` with type discriminator** (`bucket`/`milestone`), priority + status fields, `bridge_account_goal` (no allocation) — direction locked, **build deferred** | Direction set so MVP-1 schema doesn't conflict; actual build lands with savings buckets MVP slice |
| 2026-06-07 | Non-tx assets: **separate dims per concept** (`dim_account`/`dim_investment_holding`/`dim_property`/`dim_liability`), each with its own snapshot fact; net worth = UNION across snapshot facts | Coherent grains per dim; matches actual structure (units≠cash≠valuation≠liability); MVP-1 stays bank-only, expand per-slice |
| 2026-06-07 | **9 advanced DE practices committed as design goals** — metadata-driven platform, schema evolution, idempotency, dbt Semantic Layer, UC metadata backbone, data contracts, environment separation, operability trio (reconciliation+SLO+cost), spec-driven development as showcased artifact | Project's dual mandate elevates "advanced practices showcase" to first-class. LLM-powered classification dropped from MVP-1 per user. |
| 2026-06-06 | Home-lab portability **downgraded to non-goal**                         | Acknowledged trade-off of Databricks commitment; relocation later would require significant rework |
| 2026-06-06 | Primary jurisdiction: **Netherlands**; Poland as known future expansion | User-confirmed; tax engine parameterized by country, NL implemented first |
| 2026-06-06 | Tax engine principle: **build for one, design for many**                | Avoid the swamp of a generic European tax engine; expand when needed |
| 2026-06-06 | Locale override: decimal `,` + date `YYYY-MM-DD`                        | User preference, not NL default; respected by parsers + formatters |
| 2026-06-06 | Banks in MVP: ABN AMRO (NL), mBank (PL), AIB (IE); Meesman as separate ingestion family | User-specified active accounts across three jurisdictions |
| 2026-06-06 | Format priority: **CAMT.053 preferred, CSV fallback**                   | Portfolio signal + practical coverage of ABN's modern export + neobanks' CSV-only reality |
| 2026-06-06 | Parser architecture: **plugin / strategy pattern**, one class per `(bank, format)` | SOLID; new bank = new subclass, no core edits |
| 2026-06-06 | **Account auto-discovery from exports**, not user-enumerated config     | Lower friction; reduces drift between config and reality; goal/purpose metadata layered on top |
| 2026-06-06 | File drop = **Databricks Volume** (manual upload), monthly default, configurable | Matches export reality; defers PSD2/API to later iteration |
| 2026-06-06 | Meesman (investment platform) is **separate ingestion family**, deferred to FI/RE layer | Investment data shape (holdings, NAV, dividends) is not bank-transaction shape — keep MVP-1 focused on banks |
| 2026-06-06 | **Single-operator system**; no second-user UX or auth                   | Confirmed; defers all auth/multi-tenant complexity indefinitely |
| 2026-06-06 | **Owner is a data concept, not a domain concept** — no "wife"/"family" entities | Generic, reusable for anyone cloning the repo; account dim links to owner dim, accounts can have 1+ owners |
| 2026-06-06 | File-arrival mechanism is **out of scope**                              | System cares that files land in the Volume; collection logistics are the operator's problem |
| 2026-06-07 | Schema evolution covers **both** inbound (bank-side) drift and internal (warehouse-side) change, as two mechanisms meeting at the bronze-standardized boundary | Conflating them is the usual mistake; producer is uncontrolled inbound vs. controlled internally — different goals (detect/non-loss vs. intentional versioning). Full design §10.1 |
| 2026-06-07 | Breaking drift at standardized boundary → **quarantine file + alert + continue** | Best blast-radius control; good data (other accounts/files) keeps flowing; raw already landed so the file is losslessly reprocessable; strongest operability-trio signal |
| 2026-06-07 | Expected source schema → **checked-in YAML contract per `(bank, format)`**, validated by parser at ingest | Authored/reviewable/versionable artifact; doubles as contract test; serves data-contracts (#6) + metadata-driven (#1); Auto Loader inferred schema used for discovery/bootstrap only |
| 2026-06-07 | Source version marker: **CAMT ISO 20022 namespace** captured as data; **CSV header fingerprint** synthesized where no native version exists | CAMT gives a free explicit version string; CSV needs a synthesized one so drift is detectable on both format families |
| 2026-06-07 | Source-contract **versioning `<bank>_<format>_v<major>.<minor>`** in git; minor=additive, major=breaking + ADR | Disciplined, auditable evolution; breaking change is an explicit, documented event |
| 2026-06-07 | Drift observability in MVP-1 = **minimal** (`_rescued_data`-empty assertion + Elementary schema monitor); dedicated drift **registry** table deferred to multi-bank slice | Keep MVP-1 lean while proving the pattern; full registry ties to operability trio #8, lands when multiple banks make it earn its keep |
| 2026-06-07 | **ADR-002 (schema evolution)** added as MVP-1 deliverable | Procedure must exist and be documented even though MVP-1 won't exercise a real breaking change |
| 2026-06-07 | Secrets **tiered by execution context** — Databricks Secrets (runtime), GitHub Actions secrets (CI), CLI OAuth U2M + direnv/`.env` (local) | Small secret surface (no bank creds); right store per context beats one-size-fits-all; platform-coherent |
| 2026-06-07 | CI/CD → Databricks auth via **OAuth service principal (M2M)**, PAT as fallback | Modern best practice; not tied to a person; strongest portfolio signal. Caveat: **verify availability on Free Edition** before locking |
| 2026-06-07 | Local-dev secrets pattern: **direnv + gitignored `.env`** (+ committed `.env.example`); local Databricks auth via **CLI OAuth U2M** | Low ceremony, fits single operator; sops rejected as overkill (no shared secrets in git) |
| 2026-06-07 | **No secret value ever in git**; repo references scope/key names only; cloners bring their own secrets / own Free Edition login | Enforces public/private split + runnable-by-strangers; scopes created as documented setup step, values injected out-of-band |
| 2026-06-07 | **ADR-003 (secrets management, lightweight)** added as MVP-1 deliverable | Document the tiering + bring-your-own setup; lighter than ADR-002 |
| 2026-06-07 | Synthetic data: **synthesize from scratch, not anonymize real exports** | Anonymization risks residual leakage (breaks public/private split) and isn't reproducible; from-scratch is safe + seedable |
| 2026-06-07 | **Commit seeded generator + a generated sample demo set** | Out-of-the-box runnable demo *and* reproducible/regenerable; determinism is a portfolio + testability signal |
| 2026-06-07 | CAMT.053 built via **Jinja2 templates**, validated against **XSD + source contract** in CI | Few deps, full structural control, easy drift variants; validity guaranteed by the XSD/contract gate not the build method |
| 2026-06-07 | MVP-1 ships **fault-injection fixtures** alongside the realistic demo set | DQ proof (#7) + §10.1 quarantine/rescue/balance cross-check need broken data to be *demonstrable*, not just claimed |
| 2026-06-07 | Generator **bound to modelling contracts** — coherent OpngBal/ClsgBal so Option-C balance reconciliation passes on the sample | Synthetic data must satisfy the same DQ as real data, else the demo's DQ story is hollow |
| 2026-06-07 | Synthetic-data strategy documented in `data/synthetic/README.md`, **no dedicated ADR** | Mostly "how"; the one architectural call (synthesize vs anonymize) is small and captured here + in the Decision Log |
| 2026-06-07 | **PSD2 / Open Banking: hard out-of-scope, indefinitely** — manual export → Volume is the permanent ingestion model | Live API needs real creds/regulated access that breaks zero-secrets runnable-by-strangers; manual export covers monthly cadence at no cost; killed not parked. Plugin "new ingestion family" seam keeps it additive if ever reopened |
| 2026-06-07 | **MDDE: infuse philosophy, don't build the product** — adopt metadata-driven practices/conventions/MCP/AI-as-feature; do NOT build a generic pipeline compiler here | Compiler/Data-Vault/bi-temporal/multi-platform-codegen collide with Constitution V + XII and bury MVP-1; the cheap, aligned practices serve both mandate halves. MDDE-the-product, if pursued, is a separate repo. Full design §10.4 |
| 2026-06-07 | MDDE slotting rule: **adopt conventions/contracts now, defer tooling/features** | Conventions are cheap to set + expensive to retrofit; tooling only reads disciplined metadata, so it's additive later with no redesign — keeps MVP-1 small without foreclosing the future |
| 2026-06-07 | MVP-1 gains lightweight MDDE conventions (metadata discipline, module boundaries, convention skeleton, 1 Mermaid diagram); **MCP server → MVP-2**, **AI-as-feature → MVP-3+** | Establishes retrofit-expensive conventions from model #1; defers retrofit-cheap tooling |
| 2026-06-07 | No parallel metadata format — reuse **dbt `schema.yml`/`manifest.json` + UC** (build on, not beside) | Constitution V; dbt + UC already give entity/column lineage, metadata graph, and HTML docs free |
| 2026-06-07 | **Dropped for this project**: multi-platform codegen, Data Vault, bi-temporal-everywhere, custom lineage engine, 50 hand-built analyzers, Office exports, MDDE self-hosting | Conflict locked principles (V/XII/SCD-1) or are redundant with the platform / off-the-shelf (`dbt-project-evaluator`, `sqlfluff`) |
| 2026-06-07 | **ADR-004 (MDDE adoption strategy)** added as MVP-1 deliverable | Records the infuse-not-build decision + the adopt/defer/drop split; strong portfolio narrative |
| 2026-06-07 | Canonical standardized layer = **two entities** (`canonical_transaction`, `canonical_balance`) | CAMT.053 carries both transactions and OPBD/CLBD balances; balance entity feeds Option-C snapshot + cross-check |
| 2026-06-07 | `fact_transaction` grain = **one CAMT `TxDtls` (transaction detail)** | Future-proof for batched entries; grain changes are painful so choose the fine grain now; ABN personal ≈1:1 today |
| 2026-06-07 | Canonical is **source-faithful + pre-categorization**: magnitude + indicator (signed in silver); category in silver, owner via bridge; currency columns present now (EUR-trivial) | Keeps canonical a clean contract; aligns Constitution XI (design-for-many) without MVP-1 cost |
| 2026-06-07 | `meta:` convention = **richer set** on every model/column from model #1 (model: domain/layer/stereotype/grain/sensitivity/owner/source_contract/update_strategy/refresh_cadence; column: stereotype/sensitivity/pii_category) | Cheap to set per-model, expensive to retrofit; queryable surface for MVP-2 MCP; drives UC tagging + Constitution-II |
| 2026-06-07 | **Altitude boundary set**: design.md holds canonical *decisions + field groups*; exhaustive typed schema + CAMT XPath mapping belongs in `data-model.md` (spec-kit `/speckit.plan`) | User flagged the schema detail was crossing into implementation; keeps design.md at design altitude |
| 2026-06-07 | **Constitution amended v1.0.0 → v1.1.0** — added Principle XIII (Scoped to Purpose); expanded V (reuse-don't-rebuild) and VI (self-describing models) | Promote the durable, cross-cutting rules from §10.4/§10.5 to governing principles; MINOR bump per governance versioning policy |
| 2026-06-13 | **Environment separation: dev + prod only** (staging dropped) — single operator; staging hop is process overhead with no practical safety benefit for a sole developer; dev/prod catalogs still prove Asset Bundle target-awareness | Constitution IX amended (v1.1.0 → v1.1.1) |
| 2026-06-13 | **Tax engine: NL first, parameterized by country** — tax logic keyed by `country_code`; adding Poland = inserting config, not refactoring; out of scope until dedicated tax-engine MVP slice | Consistent with Constitution XI (build for one, design for many) and VI (metadata-driven); prevents hard-coded NL logic that would need a rewrite for any second jurisdiction |
| 2026-06-13 | **MVP-1 scope trimmed to minimal tracer bullet** — cut `dim_owner`/`bridge_account_owner`, `fact_account_balance_snapshot` + Option-C cross-check, Elementary, fault-injection fixtures, manual reclassification path, ADR-004, `docs/instructions` stubs; all moved to MVP-2 | These items add zero new chain links to the end-to-end proof; tracer bullet needs happy-path flow from file to dashboard, not DQ hardening or second fact tables |
| 2026-06-13 | **Multi-currency fields (`amount_eur`, `fx_rate`, `fx_rate_date`) removed from MVP-1 canonical schema** — deferred to multi-currency MVP slice | No non-euro transactions in MVP-1; stub columns with `fx_rate=1` are premature complexity with no current value; additive when the slice lands alongside real FX-rate sourcing and conversion logic |

---

## 10. Detailed Designs

Fleshed-out designs for cross-cutting concerns. Each feeds an ADR and, later, spec-kit specs. (Section 6 lists which concerns still owe a design here.)

### 10.1 Schema Evolution (resolves Q2 → ADR-002)

**Problem framing.** Two distinct surfaces, two mechanisms, meeting at the bronze-standardized boundary:
- **Inbound (bank-side) drift** — *uncontrolled* producer. Goal: detect early, never lose data, resolve deliberately.
- **Internal (warehouse-side) change** — *controlled* producer. Goal: intentional, versioned breaking changes with an audit trail.

**Contract posture per layer:**

| Layer | Posture | Mechanism | On drift |
|-------|---------|-----------|----------|
| **Landing / bronze raw** | Permissive — *never lose data* | Auto Loader PERMISSIVE + `rescuedDataColumn`; persisted schema location; append-only keyed by file+row hash (idempotency #3); capture source version marker as metadata | Unknown fields → `_rescued_data`; row still lands; drift event surfaced + alerted |
| **Bronze standardized** | Strict **canonical** contract | Parser maps `(bank,format)`-specific shape → canonical schema; validated against the checked-in source contract; Lakeflow expectations enforce required fields/types | Breaking drift → **quarantine file + alert + continue**; resolving requires parser/contract **version bump + ADR** |
| **Silver / gold (dbt)** | Strict, enforced | dbt `contract: enforced: true`, `unique_key`, source freshness, Elementary schema-change monitor | dbt build fails on break → model version bump + ADR |

**Source version marker.**
- **CAMT.053**: the ISO 20022 namespace (`…tech:xsd:camt.053.001.02`) is an explicit, free version string — captured from the XML root into bronze-raw metadata. A namespace change is an unambiguous, known drift event mapped to a parser version.
- **CSV** (no native version): synthesize a **header fingerprint** (ordered column-name hash) stored per file; fingerprint change = drift signal.

**Decided policies.**
- Breaking drift at the standardized boundary → **quarantine the offending file/rows + alert + continue**. Good data keeps flowing; the file is losslessly reprocessable because raw already landed it.
- Expected source schema → **checked-in YAML contract per `(bank, format)`**, validated by the parser at ingest (declarative, reviewable, versionable; serves data-contracts #6 + metadata-driven #1). Auto Loader inferred schema is used for discovery/bootstrap only, not as the authority.

**Mechanics.**
- **Quarantine**: dedicated table (one table with a `source` column, or `quarantine_<source>`), keyed by file + row hash + failure reason + contract version; surfaced on the DQ dashboard.
- **Canonical transaction schema** is itself a versioned contract — the stable internal target every parser maps into.
- **Versioning**: source contracts `<bank>_<format>_v<major>.<minor>` (e.g. `abn_amro_camt053_v1.0`); minor = additive, major = breaking + ADR. A namespace→contract-version mapping is kept as data.

**Breaking-change procedure (→ ADR-002):**
1. Drift detected (non-empty `_rescued_data`, failed expectation, or Elementary schema alert).
2. Triage: *additive* (new optional field) vs. *breaking* (renamed/removed/retyped required field).
3. Additive → minor bump; promote field from rescued into the canonical schema; update parser; lightweight note.
4. Breaking → major bump; write ADR; update the `(bank,format)` parser subclass; reprocess from raw.
5. No data lost at any point — permissive raw is the safety net (payoff of the layered posture).

**Drift observability.**
- **MVP-1 (minimal)**: a DQ test asserting `_rescued_data` is empty (non-empty → alert) + Elementary schema-change monitor on silver/gold.
- **Deferred (multi-bank slice)**: dedicated schema-drift **registry** table + namespace→version mapping + per-run drift report (ties to operability trio #8).

**MVP-1 footprint** (one bank, ABN AMRO CAMT.053):
- ✅ Auto Loader PERMISSIVE + `rescuedDataColumn` + persisted schema location
- ✅ Capture CAMT namespace version into bronze-raw metadata
- ✅ One checked-in contract file: `abn_amro_camt053_v1.0.yaml` (also the metadata-driven + contract-test proof)
- ✅ Lakeflow expectations on bronze standardized + dbt contracts on silver/gold (already committed)
- ✅ Quarantine table + `_rescued_data`-empty assertion
- ⏸ Elementary schema monitor → MVP-2
- ✅ ADR-002 written (procedure exists even if not exercised)
- ⏸ Multi-bank drift registry / mapping table / per-run drift report

**Open sub-threads (not blocking).**
- ~~Exact canonical transaction schema (field list)~~ — **design-level decisions now in §10.5**; exhaustive typed list + XPath mapping → `data-model.md` (spec-kit).
- Reprocess-from-raw / backfill ergonomics — design alongside the idempotency (#3) detailed design.

### 10.2 Secrets Management (resolves Q18 → ADR-003)

**Surface is small.** Manual upload to a Volume means **no bank API credentials** — the high-risk category is absent. What remains is platform/operational auth, not application-data secrets:
- Databricks auth for **CI/CD** (Asset Bundle deploy), **dbt**, and **local dev**
- **Notification webhooks** (Elementary/alerts → Slack/email) — *future*
- **FX-rate API key** — *only if* a keyed provider ever replaces ECB reference rates (ECB is keyless) — *future*
- **Not present**: bank tokens, PII secrets

**Core principle — tier by execution context:**

| Context | Store | Mechanism |
|---------|-------|-----------|
| **Runtime in workspace** (pipeline/job/app reads a secret) | **Databricks Secrets** (secret scopes) | scope/key reference, never a literal value |
| **CI/CD** (GitHub Actions → Databricks) | **GitHub Actions encrypted secrets** (environment-scoped) | **OAuth service principal (M2M)** — client id/secret; PAT fallback if Free Edition blocks M2M |
| **Local dev → Databricks** | Databricks CLI unified auth (`~/.databrickscfg` / OAuth token cache, *outside* repo) | **OAuth U2M** (`databricks auth login`) |
| **Local non-Databricks vars** | gitignored **`.env`** + committed **`.env.example`** | **direnv** auto-loads per directory |

**Hard rules:**
- **No secret value ever in git.** Repo references scope/key *names* only.
- Secret scopes created as a **documented setup step** (CLI/Terraform); values injected out-of-band by the operator; **Asset Bundles reference scopes but never carry values**.
- **Public-repo constraint (first-class):** a cloner needs *zero* of the maintainer's secrets — they authenticate with their *own* Free Edition login and create their *own* scopes. README documents bring-your-own. Ties to the runnable-by-strangers goal.
- `.gitignore` defensively covers `.env`, `.databrickscfg`, and OAuth token caches.

**MVP-1 footprint:**
- ✅ One Databricks Secrets scope defined + documented (even if it only holds a placeholder / Elementary webhook)
- ✅ CI auth via OAuth service principal M2M (**pending Free Edition verification**; PAT fallback documented)
- ✅ Local dev via CLI OAuth U2M; `.env.example` committed, `.env` gitignored
- ✅ README "Setup secrets (bring-your-own)" section
- ✅ ADR-003 written (lightweight — tiering + setup)

**Open sub-thread (not blocking).** Verify OAuth M2M service principal support on Databricks Free Edition; if unavailable, lock PAT and note in ADR-003.

### 10.3 Synthetic / Sample Data (resolves Q19)

**Principle: synthesize from scratch, never anonymize real exports.** Anonymizing real bank data risks residual leakage (defeats the public/private split) and isn't reproducible. Generating fictional data from nothing is safe, seedable, and regenerable. The synthetic data *is* the public sample data.

**Binds to prior decisions.** The generated CAMT.053 must (a) validate against the `abn_amro_camt053_v1.0` source contract (§10.1), and (b) carry coherent `OpngBal`/`ClsgBal` so the Option-C balance-reconciliation DQ test passes on the sample. The generator is a contract-bound artifact, not a throwaway.

**Approach:**
- **Seeded Python generator** (Faker for merchant/counterparty names), deterministic — same seed → identical output (reproducibility = testability + portfolio signal).
- **CAMT.053 rendered via Jinja2 templates**; output **validated against the ISO 20022 XSD + the source contract in CI**. Validity is guaranteed by the gate, not the build method, so templating's simplicity carries no correctness cost.
- **Commit both** the generator *and* a generated sample demo set → demo runs out-of-the-box, and anyone can regenerate identically.

**Realism via a persona.** One fictional NL owner, coherent financial life over ~18–24 months: monthly salary inflow, rent/mortgage, recurring subscriptions + groceries at NL-plausible merchants (Albert Heijn, Jumbo, …), utilities, jittered amounts, occasional large purchases, savings transfers. Enough signal for the category-trend dashboard to look alive and for lifestyle-inflation analysis to have something to find later.

**Two committed datasets (distinct purposes):**
1. **Realistic demo set** — clean, persona-driven; makes dashboards meaningful.
2. **Fault-injection fixtures** — small, deliberately broken: malformed XML, unknown/changed namespace, extra/missing field, type mismatch, inconsistent balance. These *prove* the DQ machinery: Lakeflow expectations fire, quarantine routes the bad file (§10.1), `_rescued_data` captures unknowns, and the Option-C cross-check catches balance errors.

**Repo layout (proposed):** `data/synthetic/` holds the generator, templates, committed sample set, fixtures, and a `README.md` documenting persona, seed, regeneration command, and the synthesize-vs-anonymize rationale.

**MVP-1 footprint:**
- ✅ Seeded Jinja2 generator + Faker, emitting CAMT.053 for the ABN persona
- ✅ XSD + `abn_amro_camt053_v1.0` contract validation wired into CI
- ✅ Committed realistic demo set (~18–24 months, one owner, EUR)
- ⏸ Fault-injection fixtures (quarantine / rescue / balance cross-check paths) → MVP-2
- ⏸ Canonical balance extraction + coherent OpngBal/ClsgBal + Option-C reconciliation → MVP-2 (with `fact_account_balance_snapshot`)
- ✅ `data/synthetic/README.md` (persona, seed, regen command, rationale)

**Open sub-thread (not blocking).** Multi-bank synthetic data (mBank/AIB CSV personas) lands with those ingestion slices — same generator framework, new templates + personas.

### 10.4 MDDE Influence — Metadata-Driven Engineering (adopt philosophy, not product → ADR-004)

**Decision (2026-06-07): infuse, don't build.** This project adopts MDDE *philosophy/practices* — queryable metadata, strong conventions, an AI-queryable model, AI-as-feature — but does **not** become a generic "compiler for data pipelines." MDDE-the-product (multi-platform SQL codegen, Data Vault, bi-temporal, custom lineage/analyzer engines, Office exports) is **out of scope here**: it collides with Constitution V (all-on-platform) and XII (Kimball) and would bury MVP-1. If ever built, it is a *separate* repo that this project could later consume.

**Guiding slotting rule:** adopt the **conventions and contracts** now (cheap to establish, expensive + inconsistent to retrofit); defer the **tooling and features** (additive later, low redesign risk because they only *read* disciplined metadata).

**Reconciliation with the stack (no parallel metadata format):** entity/attribute metadata lives in dbt `schema.yml` (+ `meta:`); ingestion contracts in §10.1; governance tags in Unity Catalog. dbt generates `manifest.json` (a metadata graph) and an HTML docs site with lineage *for free*; UC provides entity + column lineage. We build **on** these, not beside them (Constitution V). If MDDE-the-compiler is ever pursued, it would orchestrate `sqlglot` (parse/transpile/lineage) + the dbt manifest — not a hand-rolled parser.

**Adopted — and where:**

| Item | Form (on existing stack) | Slot | Why this slot |
|------|--------------------------|------|---------------|
| Metadata discipline | every dbt model/column has a description + a defined minimal `meta:` schema | **MVP-1** | cheap per-model; costly + inconsistent to retrofit across many models |
| Module boundaries | short boundary doc + directory layout (parsers / pipeline / models / metadata / docs) | **MVP-1** | structural — reorganizing later is real rework ("boundaries non-negotiable") |
| Convention skeleton | `docs/instructions/{core,platform}` stubs, entity-YAML template, `docs/adr`, structured commits | **MVP-1** (light) | sets AI-assisted norms from model #1; mostly stubs |
| Mermaid architecture diagram | one diagram in ADR-001 | **MVP-1** | already implied by ADR-001; richer diagrams/site polish deferred (zero redesign risk) |
| MCP server over metadata | Python MCP querying `manifest.json` + source contracts + UC | **MVP-2 (headline)** | high effort, low redesign risk given metadata discipline; needs a model to query first |
| AI-as-feature | LLM business-description gen from SQL; glossary/metric extraction | **MVP-3+** (own ADR) | a product feature; runs on public SQL/schema so no privacy concern |

**Dropped / out-of-scope for this project:** multi-platform SQL codegen (conflicts V); Data Vault (conflicts XII); bi-temporal everywhere (SCD-1 stands — selective reconsideration only far future); custom lineage engine (use UC + dbt); 50 hand-built analyzers (use `dbt-project-evaluator` + `sqlfluff`, cherry-pick custom checks later); Word/Excel/PowerPoint exports (no consumer); MDDE self-hosting (N/A without the product).

**MVP-1 footprint (net new, all lightweight):**
- ✅ Metadata discipline: description + defined `meta:` shape on every model/column
- ✅ Module-boundary doc + directory layout
- ✅ One Mermaid architecture diagram (in ADR-001)
- ⏸ `docs/instructions/{core,platform}` + entity-YAML template + `docs/adr` skeleton → MVP-2
- ⏸ ADR-004 (MDDE adoption strategy — infuse not build) → MVP-2
- ⏸ MCP server → MVP-2; AI-as-feature → MVP-3+; docs-site/diagram polish ungated

**Open sub-thread (not blocking).** ~~Define the minimal `meta:` schema shape~~ — **resolved in §10.5** (richer set).

### 10.5 Canonical Standardized Schema & `meta:` Convention (design-level; resolves the §10.1 + §10.4 sub-threads)

**Altitude note.** This captures *design-level* decisions — which canonical entities exist, their grain, the field *groups*, and cross-cutting conventions. The **exhaustive typed column list + exact CAMT XPath mapping is `data-model.md` territory** (produced during `/speckit.plan`); it is referenced here, not frozen here.

**Two canonical entities** at bronze-standardized (CAMT.053 yields both):
- `canonical_transaction` → `fact_transaction`. **Grain: one CAMT `TxDtls` (transaction detail)**, entry-level fields denormalized down. Future-proof for batched entries; ABN personal accounts are ≈1:1 today so no extra MVP-1 complexity in practice.
- `canonical_balance` → `fact_account_balance_snapshot` (Option C). **Grain: one balance record per statement per balance type** (OPBD/CLBD…). The opening/closing pair feeds the running-balance cross-check.

**Conventions (locked):**
- **Source-faithful**: store amount *magnitude* + `credit_debit_indicator`; the signed measure is derived in silver. `status` (BOOK/PDNG) carried; MVP-1 keeps BOOK.
- **Currency columns deferred** (`amount_eur`, `fx_rate`, `fx_rate_date`) — MVP-1 is EUR-only with no non-euro transactions; adding stub columns now is premature complexity. These land in the multi-currency MVP slice alongside FX-rate sourcing and real conversion logic.
- **Idempotency + lineage block on every canonical row**: `source_row_hash` (MERGE key, Constitution VII), `source_bank` / `source_format` / `source_contract_version` / `source_schema_version`, `statement_id`, `source_file_name`, `ingested_at`, `_rescued_data`.
- **Category and owner are NOT in canonical** — category is assigned in silver via rules; owner via `bridge_account_owner`. Canonical stays pre-categorization and source-faithful.

**Field groups (design reference; types + XPaths → `data-model.md`):**
- *canonical_transaction*: identity/idempotency (`source_row_hash`, `transaction_ref`, `end_to_end_id`, `mandate_id`); source lineage (block above); account (`account_iban`, `account_currency`, `account_name`, `servicer_bic`); core (`booking_date`, `value_date`, `amount`, `currency`, `credit_debit_indicator`, `status`); counterparty (`counterparty_name`, `counterparty_iban`, `counterparty_agent_bic`); description/classification inputs (`description`, `remittance_unstructured`, `additional_entry_info`, `bank_transaction_code`). *(Multi-currency fields `amount_eur`, `fx_rate`, `fx_rate_date` deferred to multi-currency MVP slice.)*
- *canonical_balance*: `statement_id`, `account_iban`, `balance_type`, `amount`, `currency`, `credit_debit_indicator`, `balance_date` + the lineage/idempotency block.

**`meta:` convention — RICHER set, on every model/column from model #1** (maps onto dbt `schema.yml`; `mandatory` ⇒ dbt contract constraint):
- **Model**: `domain`, `layer` (bronze_raw|bronze_standardized|silver|gold), `stereotype` (fact|dimension|bridge|snapshot|staging|raw), `grain`, `sensitivity` (public|synthetic|pii|sensitive), `owner`, `source_contract` (ingestion-derived models), `update_strategy` (merge|append|snapshot|view|incremental), `refresh_cadence` (monthly|on_demand|continuous), `glossary_term?` (optional).
- **Column**: `stereotype` (business_key|surrogate_key|foreign_key|measure|degenerate_dimension|attribute|audit), `sensitivity`, `pii_category` (none|name|account_number|identifier|location), `glossary_term?` (optional).
- This is the queryable surface the **MVP-2 MCP server** exposes; `sensitivity`/`pii_category` drive Constitution-II handling and Unity Catalog tags.
