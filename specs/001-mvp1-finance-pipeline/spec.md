# Feature Specification: MVP-1 End-to-End Finance Pipeline

**Feature Branch**: `001-mvp1-finance-pipeline`

**Created**: 2026-06-13

**Status**: Draft

**Input**: User description: "MVP-1 tracer bullet: end-to-end personal finance pipeline on Databricks Free Edition."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ingest and View Categorized Spending (Priority: P1)

As the operator, I place my bank account export files in the designated ingestion location, and the pipeline automatically processes them so I can see my spending broken down by category over time on a dashboard.

**Why this priority**: This is the core value proposition — transforming raw bank data into actionable spending insights. Without this working end-to-end, nothing else matters.

**Independent Test**: Drop one CAMT.053 export file into the ingestion location and verify that — without any further operator action — transactions appear on the spending dashboard categorized by type with correct amounts and dates within a few minutes.

**Acceptance Scenarios**:

1. **Given** a valid CAMT.053 export file is placed in the ingestion location, **When** the pipeline runs, **Then** all transactions from that file appear in the reporting layer with amounts, dates, descriptions, and assigned categories.
2. **Given** a transaction whose description matches no category rule, **When** the pipeline processes it, **Then** it is assigned to an "Uncategorized" default category rather than dropped or errored.
3. **Given** a valid export file has been processed, **When** I open the spending dashboard, **Then** I can see spending totals grouped by category and by time period (month and quarter).
4. **Given** a category rule has been updated (e.g., a merchant moved from "Groceries" to "Household"), **When** the pipeline runs next, **Then** all historical transactions matching the updated rule are re-categorized automatically, and the dashboard reflects the corrected categorization without any manual backfill step.

---

### User Story 2 - Reproduce the Pipeline from Scratch (Priority: P2)

As a developer cloning the repository, I can run the complete pipeline end-to-end using committed synthetic bank data, with no access to the maintainer's accounts, credentials, or real financial data.

**Why this priority**: Reproducibility is the proof of the portfolio piece (Constitution Principle III). A pipeline only the author can run proves nothing.

**Independent Test**: Clone the repository into a fresh Databricks workspace, follow the README, and run the pipeline against synthetic data — all dashboard outputs must appear correctly with no maintainer credentials required.

**Acceptance Scenarios**:

1. **Given** a fresh clone of the repository, **When** the setup steps are followed using the synthetic data included in the repo, **Then** the pipeline runs end-to-end without requiring any real bank exports or the maintainer's credentials.
2. **Given** the synthetic data generator, **When** it is run, **Then** it produces schema-valid export files that exercise both normal and edge-case transaction scenarios.
3. **Given** the committed synthetic dataset, **When** the pipeline runs against it, **Then** expected outputs (category totals, record counts) match documented expected values, providing a regression baseline.

---

### User Story 3 - Trust Data Quality (Priority: P3)

As the operator, I can trust that every record is accounted for — either correctly processed or explicitly quarantined with an explanation — so I know the pipeline never silently discards or misrepresents data.

**Why this priority**: Financial data requires auditability. Silent data loss would make the system unreliable for real-world use and undermine the portfolio's data quality claims.

**Independent Test**: Inject deliberately malformed records into the ingestion location alongside valid ones; verify valid records process normally while bad records appear in the quarantine store with error details.

**Acceptance Scenarios**:

1. **Given** a file containing both valid transactions and records that violate the expected schema, **When** the pipeline runs, **Then** valid records are processed normally and invalid records are routed to a quarantine area with the violation reason recorded.
2. **Given** a completed pipeline run, **When** I compare total input record count against processed-plus-quarantined count, **Then** the totals match with zero unaccounted records.
3. **Given** a file where the raw schema has drifted unexpectedly (new or renamed fields), **When** the pipeline runs, **Then** overflow fields are captured in a designated column rather than silently dropped, and an observable alert fires when any overflow data is detected.
4. **Given** the quarantine area has records, **When** I query it, **Then** I can see the original record, the pipeline run that flagged it, and the specific rule that was violated.

---

### User Story 4 - Deploy Safely to Dev and Prod (Priority: P4)

As the operator, I can deploy and test changes in an isolated development environment before promoting them to production, with no risk of a dev run contaminating production data.

**Why this priority**: Environment isolation prevents accidental overwrites of real data during development and is a prerequisite for safe iterative development.

**Independent Test**: Deploy the pipeline to the dev environment, run it against synthetic data, then deploy to prod — verify that actions in dev do not alter prod data or configuration.

**Acceptance Scenarios**:

1. **Given** a code change to the pipeline, **When** it is deployed to the dev environment, **Then** it runs against dev-isolated storage and catalog, with no changes made to the prod catalog or storage.
2. **Given** a change validated in dev, **When** it is promoted and deployed to prod, **Then** the prod pipeline reflects the change and continues to process data correctly.
3. **Given** a CI/CD check, **When** a change is submitted, **Then** automated checks run and must pass before deployment proceeds.

---

### User Story 5 - Discover and Understand the Data Model (Priority: P5)

As the operator or a reviewer of the portfolio, I can explore the data model through catalog metadata — every table and column is described and tagged with its purpose and sensitivity level — without needing to read source code.

**Why this priority**: Self-describing models are a core MDDE principle (Constitution Principle VI) and a portfolio differentiator; they also enable AI-assisted exploration of the catalog.

**Independent Test**: Open the data catalog and browse any table or column without opening any code files — all descriptions and metadata tags must be present and meaningful.

**Acceptance Scenarios**:

1. **Given** the analytical data model is deployed, **When** a user browses the catalog, **Then** every table and column has a human-readable description and a structured metadata tag (stereotype, grain, domain, sensitivity).
2. **Given** the architecture documentation, **When** it is reviewed, **Then** a single diagram illustrates the complete end-to-end data flow from ingestion through to the dashboard.
3. **Given** categorization rules need updating, **When** a change is made to the configuration, **Then** the updated rules take effect without any changes to pipeline logic or code.

---

### Edge Cases

- A file placed in the ingestion location a second time (or a re-triggered run) is handled by record-level deduplication: the system re-processes all files but writes no new fact rows for transactions already present.
- Two export files covering overlapping date ranges (e.g., Jan–Feb and Feb–Mar exports both containing February transactions) are handled transparently: the raw and standardised layers retain all rows from both files for full provenance; the reporting layer deduplicates to one row per real-world transaction using a stable transaction identifier, so February transactions appear exactly once on the dashboard regardless of how many files contained them.
- A valid export file containing zero transactions is processed normally: no records are added to the fact table, no error is raised, and the file is not flagged as problematic.
- A file that cannot be parsed at all (structurally corrupt or wrong format) is logged to a file-level error store (filename, error reason, timestamp), an alert is triggered, and the pipeline continues processing any remaining files in the ingestion location — the bad file does not block other files.
- A previously unseen account identifier in an incoming file causes a new account dimension record to be created automatically using the information present in the file; transactions from that account are processed normally.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST accept ABN AMRO CAMT.053 XML export files placed in the designated ingestion location and process them without manual per-file intervention.
- **FR-002**: The system MUST extract all standard transaction fields from incoming files: amount, currency, transaction date, value date, counterparty, description, and account identifier.
- **FR-003**: The system MUST preserve a verbatim copy of every ingested record in a raw storage layer; no records are filtered or modified at the point of ingestion.
- **FR-004**: The system MUST validate each record against defined quality rules at the raw-to-standardized transition, routing failing records to a quarantine store and recording the specific rule violated and source file.
- **FR-005**: The system MUST map validated raw records to a canonical schema that standardizes field names, data types, and formats.
- **FR-007**: The system MUST assign every transaction to a spending category using maintainable description-match rules stored in configuration; transactions matching no rule MUST receive an "Uncategorized" default, never a null. When category rules are updated, the system MUST automatically re-categorize all historical transactions on the next pipeline run, with no manual backfill step required.
- **FR-008**: The system MUST produce a dimensional data model with fact records for each transaction and dimension tables for accounts, dates, and spending categories.
- **FR-009**: The system MUST provide a dashboard view showing spending by category over time, with filtering by time period.
- **FR-010**: The system MUST support independent deployment to dev and prod environments, with strict data and catalog isolation between them.
- **FR-011**: The system MUST include a synthetic data generator that produces schema-valid CAMT.053 XML files, with at least one committed dataset that covers both normal transactions and deliberately invalid records.
- **FR-012**: The repository MUST include three architectural decision records: one covering the overall architecture, one covering schema evolution strategy, and one covering secrets management.
- **FR-013**: Every table and column in the analytical model MUST carry a human-readable description and a structured metadata block (at minimum: stereotype, grain, domain, sensitivity) discoverable through the data catalog without reading source code.
- **FR-014**: The repository MUST include a single architecture diagram showing the complete data flow from file ingestion through to the dashboard.
- **FR-015**: Data quality checks MUST be enforced at the raw-to-standardized transition and at each subsequent transformation step in the analytical model, with at least one check per layer.
- **FR-016**: Any overflow or rescued data from unexpected schema drift MUST be captured in a designated field and MUST trigger an observable alert condition; a committed test fixture MUST exercise this alert path.
- **FR-017**: The system MUST deduplicate transactions using a stable unique key derived from each source record; re-ingesting the same record — whether from a re-dropped file or a re-triggered pipeline run — MUST produce no new row in the fact table.
- **FR-018**: The system MUST detect new files in the ingestion location automatically and initiate pipeline processing without requiring any operator action beyond placing the file.
- **FR-019**: When a file cannot be parsed at all (e.g., structurally corrupt XML, wrong file type), the system MUST log it to a file-level error store (filename, error reason, timestamp), trigger an observable alert, and continue processing any other files present — a single bad file MUST NOT halt processing of the remaining ingestion queue.
- **FR-021**: An operator MUST be able to deploy to dev or prod by supplying credentials as environment variables (`BUNDLE_VAR_warehouse_id`, `BUNDLE_VAR_operator_email`) via a local `.env` file or CI secrets — no secret or user-specific credential may appear in a committed file. `databricks bundle validate` MUST fail loudly if either variable is unset.

### Key Entities

- **Transaction (fact)**: A single financial event — debit or credit — with a stable unique identifier from the source record, amount in original currency, transaction date, value date, description, counterparty, account reference, and assigned category. The unique identifier is the deduplication key; one row per unique transaction regardless of how many times the source file is ingested.
- **Account (dimension)**: A bank account identified by its account number, with associated bank name and account type (e.g. current, savings). Updated in place when attributes change (no history kept).
- **Date (dimension)**: A calendar date enriched with year, month name, quarter, week number, and day-of-week attributes. One row per calendar day, pre-populated for the full date range of the data.
- **Category (dimension)**: A spending category with a display name and description-match rules for automatic assignment. Updated in place when rules or names change (no history kept).
- **CAMT.053 Export**: A bank-generated XML file representing an account statement over a date range, conforming to the ISO 20022 CAMT.053 standard.
- **Quarantine Record**: A copy of a record that failed a data quality rule, annotated with the violated rule name, source file, and pipeline run timestamp.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A complete pipeline run — from placing a CAMT.053 file in the ingestion location to the data appearing on the spending dashboard — completes without any manual intervention beyond the initial trigger.
- **SC-002**: A developer with no prior knowledge of the project can clone the repository, follow the documented setup steps, and run the pipeline end-to-end against committed synthetic data within a fresh workspace, seeing correct outputs, without access to any of the maintainer's credentials or real bank data.
- **SC-003**: 100% of input records are accounted for in every pipeline run — either present in the fact table or captured in the quarantine store — with zero untracked data loss.
- **SC-004**: Every transaction record in the fact table carries a non-null category assignment.
- **SC-005**: Category spending totals on the dashboard are verifiable against direct sums of the underlying transaction records, with no unexplained discrepancies.
- **SC-006**: Deploying and running the pipeline in the dev environment produces zero changes to prod data or catalog objects.
- **SC-007**: All data quality violations are queryable (rule violated, source record, run timestamp) within the quarantine store; no violation is silently suppressed.
- **SC-008**: Every table and column in the analytical layer has a description and metadata tag visible in the catalog; zero models or columns are missing metadata at the time of deployment.
- **SC-009**: The synthetic data generator produces files that pass schema validation; this is verified as part of the committed test suite.
- **SC-010**: At least one committed test fixture contains deliberately invalid records; running the pipeline against it demonstrably routes those records to quarantine, not the fact table.
- **SC-011**: From the moment a file is placed in the ingestion location to transactions appearing on the spending dashboard, the elapsed time is under 5 minutes, with no operator action required beyond the file drop.

## Assumptions

- ABN AMRO is the sole bank source for MVP-1; additional bank parsers are future scope.
- The operator is the only user of the system; no multi-user access, authentication, or authorization layer is in scope (Constitution Principle IV).
- Category rules are maintained as committed configuration files; no UI for category management is in scope for MVP-1.
- Historical CAMT.053 exports can be bulk-loaded by placing all files in the ingestion location. Idempotency is enforced at the record level: the system always processes all available files but deduplicates using each transaction's stable unique source key, so re-running or re-dropping a file never produces duplicate fact rows. Files dropped within a 60-second window are batched into a single pipeline run; files dropped more than 60 seconds apart each trigger their own run.
- EUR is the reporting currency. Currency conversion from non EUR transactions to EUR using public conversion sources for the transaction date is not in scope for MVP-1 but will be a feature in the future.
- The spending dashboard is accessible only within the operator's workspace; no public embedding or external access is required.
- Synthetic data is generated from scratch using a seeded, deterministic generator; it is never derived from, anonymized from, or based on real financial exports.
- The repository is public; real financial data, credentials, and PII never enter it (Constitution Principle II).
- A developer cloning the repository needs only a personal Databricks Free Edition account; no other services, subscriptions, or cloud accounts are required.
- Account dimension records are updated in place when attributes change; historical attribute values are not preserved (SCD Type 1 for accounts and categories).

## Clarifications

### Session 2026-06-13

- Q: When a category rule is updated, what should happen to transactions already processed under the old rule? → A: Re-categorize all historical transactions automatically on the next pipeline run (fully retroactive, no manual step).
- Q: When the same CAMT.053 file is re-dropped or the pipeline is re-triggered, how is idempotency enforced? → A: Record-level deduplication using a stable unique key from each source record; no file-level tracking.
- Q: How is the pipeline triggered? → A: File-arrival trigger — a Databricks Workflow with a `file_arrival` trigger on the ingestion Volume path fires automatically when a new CAMT file is uploaded. No scheduled cron; the operator drops a file and the pipeline starts within seconds, with dashboard results visible within a few minutes. No additional action required.
- Q: When a file cannot be parsed at all, what should the system do? → A: Log to a file-level error store (filename, error reason, timestamp), trigger an alert, and continue processing remaining files — the bad file does not halt the pipeline.

### Session 2026-06-20

- Q: What is the intended trigger behaviour when multiple CAMT files are dropped at once (bulk historical load)? → A: Batch files dropped within a 60-second window into one pipeline run; `file_arrival` trigger configured with `min_time_between_triggers_seconds: 60`. Files dropped more than 60 seconds apart each fire their own run.
