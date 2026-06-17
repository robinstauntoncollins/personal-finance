-- 100% accounting check (SC-003): every canonical row must appear either in
-- fact_transaction (via its natural key) or in quarantine_transaction.
-- Returns rows that are unaccounted for — test fails if any rows returned.
--
-- Cross-file dedup losers are handled correctly: they share a natural key with
-- the winning fact row, so NOT EXISTS finds a matching fact row for them too.
SELECT c.source_row_hash
FROM {{ source('bronze', 'canonical_transaction') }} c
WHERE
    -- not in quarantine
    c.source_row_hash NOT IN (
        SELECT source_row_hash
        FROM {{ source('bronze', 'quarantine_transaction') }}
    )
    -- and not represented in fact_transaction (even via a cross-file dedup loser)
    AND NOT EXISTS (
        SELECT 1
        FROM {{ ref('fact_transaction') }} f
        WHERE f.transaction_natural_key = SHA2(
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
