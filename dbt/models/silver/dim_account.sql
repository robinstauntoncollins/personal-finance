{{
  config(
    materialized = 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'account_iban',
    contract = {'enforced': true}
  )
}}

WITH source AS (
    SELECT
        account_iban,
        account_currency,
        account_name,
        servicer_bic,
        booking_date
    FROM {{ ref('stg_canonical_transaction') }}
    {% if is_incremental() %}
    WHERE booking_date >= (SELECT MAX(last_seen_date) FROM {{ this }})
    {% endif %}
),

aggregated AS (
    SELECT
        account_iban,
        MAX(account_currency)   AS account_currency,
        MAX(account_name)       AS account_name,
        MAX(servicer_bic)       AS servicer_bic,
        MIN(booking_date)       AS first_seen_date,
        MAX(booking_date)       AS last_seen_date
    FROM source
    GROUP BY account_iban
)

SELECT
    MD5(account_iban)                   AS account_sk,
    account_iban,
    account_currency,
    account_name,
    servicer_bic,
    CASE
        WHEN servicer_bic = 'ABNANL2A' THEN 'ABN AMRO'
        WHEN servicer_bic IS NOT NULL   THEN servicer_bic
        ELSE 'Unknown'
    END                                 AS bank_name,
    'current'                           AS account_type,
    first_seen_date,
    last_seen_date,
    current_timestamp()                 AS dbt_updated_at
FROM aggregated
