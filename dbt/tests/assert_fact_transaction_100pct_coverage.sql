-- 100% accounting check (SC-003): every canonical row must appear either in
-- fact_transaction (via its natural key) or in quarantine_transaction.
-- Returns rows that are unaccounted for — test fails if any rows returned.
--
-- Cross-file duplicates do NOT trigger this: they share a natural key with a
-- winning fact row, so the NOT EXISTS subquery finds them via c2.
SELECT c.source_row_hash
FROM {{ source('bronze', 'canonical_transaction') }} c
WHERE
    -- not in quarantine
    c.source_row_hash NOT IN (
        SELECT source_row_hash
        FROM {{ source('bronze', 'quarantine_transaction') }}
    )
    -- and not represented in fact_transaction (even via a cross-file duplicate)
    AND NOT EXISTS (
        SELECT 1
        FROM {{ ref('fact_transaction') }} f
        JOIN {{ source('bronze', 'canonical_transaction') }} c2
            ON f.source_row_hash = c2.source_row_hash
        WHERE
            c2.transaction_natural_key = SHA2(
                CONCAT_WS('|',
                    c.account_iban,
                    CAST(c.booking_date AS STRING),
                    CAST(c.amount AS STRING),
                    c.credit_debit_indicator,
                    COALESCE(c.transaction_ref, ''),
                    COALESCE(c.end_to_end_id, '')
                ),
                256
            )
    )
