import hashlib
from datetime import date
from decimal import Decimal


def _sha256(*parts: str) -> str:
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode()).hexdigest()


def compute_source_row_hash(
    file_name: str,
    statement_id: str,
    ntry_ref: str | None,
    tx_idx_in_entry: int,
) -> str:
    """File-scoped idempotency key for one TxDtls row.

    Stable across re-ingestion of the same file and across parser version upgrades
    because it is derived from structural position rather than field content.
    """
    return _sha256(
        file_name,
        statement_id,
        ntry_ref or "",
        str(tx_idx_in_entry),
    )


def compute_transaction_natural_key(
    account_iban: str,
    booking_date: date,
    amount: Decimal,
    credit_debit_indicator: str,
    ntry_ref: str | None,
    end_to_end_id: str | None,
) -> str:
    """Cross-file deduplication key for gold.fact_transaction.

    Two canonical rows from different CAMT.053 overlapping date-range exports that
    represent the same real-world transaction will produce the same natural key,
    allowing fact_transaction to deduplicate them by taking the earliest-ingested row.
    """
    return _sha256(
        account_iban,
        str(booking_date),
        str(amount),
        credit_debit_indicator,
        ntry_ref or "",
        end_to_end_id or "",
    )
