# Synthetic CAMT.053 Data Generator

Generates deterministic, schema-valid ABN AMRO CAMT.053 XML files for pipeline testing.
All data is seeded with Faker — no real financial information is used or derived.

## Usage

```bash
uv sync --extra synthetic

# Generate default demo dataset (seed=42, 18 months)
uv run python data/synthetic/generator.py --output data/synthetic/sample/

# Custom run
uv run python data/synthetic/generator.py --seed 42 --months 20 --output data/synthetic/sample/

# Generate file with invalid records (for DQ testing)
uv run python data/synthetic/generator.py --seed 999 --months 1 --inject-invalid 2 --output tests/fixtures/
```

## Committed Demo Dataset (seed=42, months=20)

Regression baseline — `pytest tests/unit/test_generator.py` verifies these counts.

| File | Entries | Valid | Notes |
|------|---------|-------|-------|
| demo_2024_01.xml | 9 | 9 | |
| demo_2024_02.xml | 11 | 11 | |
| demo_2024_03.xml | 12 | 12 | |
| demo_2024_04.xml | 11 | 11 | |
| demo_2024_05.xml | 10 | 10 | |
| demo_2024_06.xml | 14 | 14 | |
| demo_2024_07.xml | 13 | 13 | |
| demo_2024_08.xml | 12 | 12 | |
| demo_2024_09.xml | 14 | 14 | |
| demo_2024_10.xml | 12 | 12 | |
| demo_2024_11.xml | 13 | 13 | |
| demo_2024_12.xml | 11 | 11 | |
| demo_2025_01.xml | 11 | 11 | |
| demo_2025_02.xml | 14 | 14 | |
| demo_2025_03.xml | 15 | 15 | |
| demo_2025_04.xml | 16 | 16 | |
| demo_2025_05.xml | 13 | 13 | |
| demo_2025_06.xml | 15 | 15 | |
| demo_2025_07.xml | 13 | 13 | |
| demo_2025_08.xml | 12 | 12 | |
| **Total** | **251** | **251** | |

## DQ Test Fixture

`tests/fixtures/dq_test_with_invalid.xml` — generated with `--seed 999 --inject-invalid 2`.
Contains 13 entries: 11 valid + 2 invalid (one missing booking_date, one with amount=0).
Used by SC-010 to verify quarantine routing.

## NL Persona

- Account: `NL91ABNA0417164300` (ABN AMRO, BIC `ABNANL2A`)
- Merchants: Dutch chains (Albert Heijn, Jumbo, NS, Vattenfall, etc.)
- Currency: EUR only (MVP-1 constraint)
- Locale: `nl_NL` via Faker
