#!/usr/bin/env python3
"""Synthetic CAMT.053 data generator for the personal-finance pipeline.

Generates deterministic, seeded CAMT.053 XML files that are schema-valid,
contain no real financial data, and exercise both normal and invalid record paths.

Usage:
    python generator.py --seed 42 --months 18 --output data/synthetic/sample/
    python generator.py --seed 999 --months 1 --inject-invalid 2 --output tests/fixtures/
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path

from faker import Faker
from jinja2 import Environment, FileSystemLoader

_HERE = Path(__file__).parent
_TEMPLATE_DIR = _HERE / "templates"
_XSD_PATH = Path(__file__).parent.parent / "schemas" / "camt.053.001.02.xsd"
_ACCOUNT_IBAN = "NL91ABNA0417164300"
_SERVICER_BIC = "ABNANL2A"
_CURRENCY = "EUR"

# Deterministic merchant pool so the same seed always gives the same merchants
_GROCERY_MERCHANTS = [
    ("Albert Heijn 1234", "NL20INGB0001234567", "PMNT/ICDT/DMCT"),
    ("Jumbo Supermarkt", "NL21RABO0123456789", "PMNT/ICDT/DMCT"),
    ("Lidl Nederland", "NL22ABNA0987654321", "PMNT/ICDT/DMCT"),
    ("Plus Supermarkt", "NL23TRIO0987654320", "PMNT/ICDT/DMCT"),
    ("Dirk van den Broek", "NL24KNAB0987654322", "PMNT/ICDT/DMCT"),
]
_TRANSPORT_MERCHANTS = [
    ("NS Reizigers", "NL25ABNA0000000001", "PMNT/ICDT/DMCT"),
    ("OV-chipkaart", "NL26RABO0000000002", "PMNT/ICDT/DMCT"),
    ("GVB Amsterdam", "NL27INGB0000000003", "PMNT/ICDT/DMCT"),
]
_DINING_MERCHANTS = [
    ("Thuisbezorgd.nl", "NL28ABNA0000000010", "PMNT/ICDT/DMCT"),
    ("McDonalds Nederland", "NL29RABO0000000011", "PMNT/ICDT/DMCT"),
    ("Restaurant De Zon", "NL30INGB0000000012", "PMNT/ICDT/DMCT"),
]
_UTILITY_MERCHANTS = [
    ("Vattenfall Nederland", "NL31ABNA0000000020", "PMNT/ICDT/DMCT"),
    ("Ziggo B.V.", "NL32RABO0000000021", "PMNT/ICDT/DMCT"),
    ("KPN N.V.", "NL33INGB0000000022", "PMNT/ICDT/DMCT"),
]
_ENTERTAINMENT_MERCHANTS = [
    ("Netflix International", "NL34ABNA0000000030", "PMNT/ICDT/DMCT"),
    ("Spotify AB", "NL35RABO0000000031", "PMNT/ICDT/DMCT"),
]


def _make_entry(
    rng: random.Random,
    fake: Faker,
    booking_date: date,
    merchant: tuple,
    credit_debit: str,
    amount: float,
    inject_invalid: bool = False,
) -> dict:
    name, iban, btc = merchant
    entry = {
        "ntry_ref": f"REF-{rng.randint(100000, 999999)}",
        "amount": 0.0 if inject_invalid and rng.random() < 0.5 else amount,
        "currency": _CURRENCY,
        "credit_debit_indicator": credit_debit,
        "booking_date": booking_date.isoformat() if not (inject_invalid and rng.random() < 0.5) else None,
        "value_date": booking_date.isoformat(),
        "bank_transaction_code": btc,
        "end_to_end_id": f"E2E-{rng.randint(1000000, 9999999)}",
        "mandate_id": None,
        "counterparty_name": name,
        "counterparty_iban": iban,
        "description": name,
        "remittance_unstructured": f"Betaling {name}",
        "additional_tx_info": None,
    }
    # Ensure at least one invalid field if inject_invalid
    if inject_invalid and entry["amount"] != 0.0 and entry["booking_date"] is not None:
        entry["booking_date"] = None
    return entry


def generate_month(
    year: int,
    month: int,
    rng: random.Random,
    fake: Faker,
    n_invalid: int = 0,
) -> list[dict]:
    """Generate transaction entries for one calendar month."""
    _, days_in_month = monthrange(year, month)
    entries = []

    def rand_date() -> date:
        return date(year, month, rng.randint(1, days_in_month))

    # Groceries: 3-6 debits
    for _ in range(rng.randint(3, 6)):
        merchant = rng.choice(_GROCERY_MERCHANTS)
        amount = round(rng.uniform(12.50, 95.00), 2)
        entries.append(_make_entry(rng, fake, rand_date(), merchant, "DBIT", amount))

    # Transport: 1-3 debits
    for _ in range(rng.randint(1, 3)):
        merchant = rng.choice(_TRANSPORT_MERCHANTS)
        amount = round(rng.uniform(2.50, 45.00), 2)
        entries.append(_make_entry(rng, fake, rand_date(), merchant, "DBIT", amount))

    # Dining: 1-2 debits
    for _ in range(rng.randint(1, 2)):
        merchant = rng.choice(_DINING_MERCHANTS)
        amount = round(rng.uniform(8.00, 55.00), 2)
        entries.append(_make_entry(rng, fake, rand_date(), merchant, "DBIT", amount))

    # Utilities: 2 debits (fixed merchants, monthly cycle)
    for merchant in [_UTILITY_MERCHANTS[0], _UTILITY_MERCHANTS[1]]:
        amount = round(rng.uniform(35.00, 120.00), 2)
        entries.append(_make_entry(rng, fake, date(year, month, 1), merchant, "DBIT", amount))

    # Entertainment: 1-2 debits
    for _ in range(rng.randint(1, 2)):
        merchant = rng.choice(_ENTERTAINMENT_MERCHANTS)
        amount = round(rng.choice([9.99, 12.99, 15.99]), 2)
        entries.append(_make_entry(rng, fake, date(year, month, 25), merchant, "DBIT", amount))

    # Salary: 1 credit on the 25th
    salary_merchant = ("Werkgever B.V.", "NL40ABNA0000000099", "PMNT/RCDT/SALA")
    salary_amount = round(rng.uniform(2800.0, 4200.0), 2)
    entries.append(_make_entry(rng, fake, date(year, month, 25), salary_merchant, "CRDT", salary_amount))

    # Inject invalid records (missing booking_date or zero amount)
    for i in range(n_invalid):
        merchant = rng.choice(_GROCERY_MERCHANTS)
        # Alternate between the two invalid types
        entry = _make_entry(rng, fake, rand_date(), merchant, "DBIT", 25.00, inject_invalid=True)
        entries.append(entry)

    # Sort by booking_date (None last)
    entries.sort(key=lambda e: e["booking_date"] or "9999-12-31")
    return entries


def render_month(
    year: int,
    month: int,
    entries: list[dict],
    account_iban: str = _ACCOUNT_IBAN,
) -> str:
    env = Environment(loader=FileSystemLoader(str(_TEMPLATE_DIR)))
    template = env.get_template("camt053.xml.j2")
    ts = datetime(year, month, 1, 0, 0, 0).isoformat()
    _, days = monthrange(year, month)
    return template.render(
        msg_id=f"MSG-{year}{month:02d}-SYNTHETIC",
        statement_id=f"STMT-{year}{month:02d}",
        created_dt=ts,
        from_dt=f"{year}-{month:02d}-01T00:00:00",
        to_dt=f"{year}-{month:02d}-{days:02d}T23:59:59",
        account_iban=account_iban,
        account_name="Betaalrekening NL",
        servicer_bic=_SERVICER_BIC,
        currency=_CURRENCY,
        entries=entries,
    )


def validate_xsd(xml_content: str, xsd_path: Path) -> None:
    """Validate XML against XSD. Raises xmlschema.XMLSchemaValidationError on failure."""
    import xmlschema
    schema = xmlschema.XMLSchema(str(xsd_path))
    schema.validate(xml_content)


def main():
    parser = argparse.ArgumentParser(description="Generate synthetic CAMT.053 XML files.")
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42)")
    parser.add_argument("--months", type=int, default=18, help="Number of months to generate (default: 18)")
    parser.add_argument("--output", type=Path, default=_HERE / "sample", help="Output directory")
    parser.add_argument("--inject-invalid", type=int, default=0, dest="inject_invalid",
                        help="Number of invalid records to inject per file (default: 0)")
    parser.add_argument("--no-validate", action="store_true", help="Skip XSD validation")
    args = parser.parse_args()

    rng = random.Random(args.seed)
    fake = Faker("nl_NL")
    Faker.seed(args.seed)

    args.output.mkdir(parents=True, exist_ok=True)

    # Start 'months' months before 2024-01
    start_year, start_month = 2024, 1
    total_records = 0

    for i in range(args.months):
        year = start_year + (start_month - 1 + i) // 12
        month = (start_month - 1 + i) % 12 + 1

        # Distribute invalid records across files; put all in last file if inject_invalid > 0
        n_invalid = args.inject_invalid if i == args.months - 1 else 0

        entries = generate_month(year, month, rng, fake, n_invalid)
        xml_content = render_month(year, month, entries)

        if not args.no_validate and _XSD_PATH.exists():
            try:
                validate_xsd(xml_content, _XSD_PATH)
            except Exception as exc:
                print(f"XSD validation failed for {year}-{month:02d}: {exc}", file=sys.stderr)
                sys.exit(1)

        out_file = args.output / f"demo_{year}_{month:02d}.xml"
        out_file.write_text(xml_content, encoding="utf-8")
        valid_count = sum(1 for e in entries if e["booking_date"] and e["amount"] > 0)
        print(f"  {out_file.name}: {len(entries)} entries ({valid_count} valid, {n_invalid} invalid)")
        total_records += len(entries)

    print(f"\nTotal: {args.months} files, {total_records} records")
    print(f"Output: {args.output.resolve()}")


if __name__ == "__main__":
    main()
