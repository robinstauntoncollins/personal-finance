{{
  config(
    materialized = 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'transaction_natural_key',
    contract = {'enforced': true}
  )
}}

WITH canonical AS (
    SELECT *
    FROM {{ ref('stg_canonical_transaction') }}
    {% if is_incremental() %}
    WHERE ingested_at >= (SELECT MAX(ingested_at) FROM {{ this }})
    {% endif %}
),

-- Cross-file deduplication: assign row number partitioned by the natural key,
-- ordered by ingested_at ASC so the earliest-ingested file wins.
with_natural_key AS (
    SELECT
        *,
        SHA2(
            CONCAT_WS('|',
                account_iban,
                CAST(booking_date AS STRING),
                CAST(amount AS STRING),
                credit_debit_indicator,
                COALESCE(transaction_ref, ''),
                COALESCE(end_to_end_id, '')
            ),
            256
        ) AS transaction_natural_key,
        ROW_NUMBER() OVER (
            PARTITION BY
                account_iban,
                booking_date,
                amount,
                credit_debit_indicator,
                COALESCE(transaction_ref, ''),
                COALESCE(end_to_end_id, '')
            ORDER BY ingested_at ASC
        ) AS file_rank
    FROM canonical
),

deduped AS (
    SELECT * FROM with_natural_key WHERE file_rank = 1
),

-- Category assignment: cross join with rules, pick highest-priority match.
-- REGEXP_LIKE is case-sensitive in Spark SQL; patterns use (?i) for case-insensitivity.
ranked_rules AS (
    SELECT
        d.transaction_natural_key,
        r.category_name,
        ROW_NUMBER() OVER (
            PARTITION BY d.transaction_natural_key
            ORDER BY r.priority ASC
        ) AS match_rank
    FROM deduped d
    CROSS JOIN {{ ref('category_rules') }} r
    WHERE
        (d.description IS NOT NULL AND REGEXP_LIKE(d.description, r.pattern))
        OR (d.remittance_unstructured IS NOT NULL AND REGEXP_LIKE(d.remittance_unstructured, r.pattern))
),

best_match AS (
    SELECT transaction_natural_key, category_name
    FROM ranked_rules
    WHERE match_rank = 1
),

dim_cat AS (
    SELECT category_sk, category_name FROM {{ ref('dim_category') }}
),

dim_acc AS (
    SELECT account_sk, account_iban FROM {{ ref('dim_account') }}
)

SELECT
    MD5(d.transaction_natural_key)                              AS transaction_sk,
    d.transaction_natural_key,
    d.source_row_hash,
    acc.account_sk,
    d.booking_date                                              AS date_sk,
    COALESCE(cat.category_sk, MD5('Uncategorized'))             AS category_sk,
    d.booking_date,
    d.value_date,
    d.signed_amount,
    d.amount,
    d.currency,
    d.credit_debit_indicator,
    d.counterparty_name,
    d.counterparty_iban,
    d.description,
    d.remittance_unstructured,
    d.bank_transaction_code,
    CASE
        WHEN COALESCE(bm.category_name, 'Uncategorized') = 'Uncategorized' THEN FALSE
        ELSE TRUE
    END                                                         AS is_categorized,
    d.reversal_indicator,
    d.source_bank,
    d.source_file_name,
    d.ingested_at,
    current_timestamp()                                         AS dbt_updated_at
FROM deduped d
LEFT JOIN best_match bm
    ON bm.transaction_natural_key = d.transaction_natural_key
LEFT JOIN dim_cat cat
    ON cat.category_name = COALESCE(bm.category_name, 'Uncategorized')
LEFT JOIN dim_acc acc
    ON acc.account_iban = d.account_iban
