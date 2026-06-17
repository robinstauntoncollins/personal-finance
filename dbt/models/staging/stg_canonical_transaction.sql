{{
  config(
    materialized = 'view',
    contract = {'enforced': true}
  )
}}

SELECT
    source_row_hash,
    transaction_ref,
    end_to_end_id,
    mandate_id,
    tx_idx_in_entry,
    source_bank,
    source_format,
    source_contract_version,
    source_schema_version,
    statement_id,
    source_file_name,
    ingested_at,
    account_iban,
    account_currency,
    account_name,
    servicer_bic,
    booking_date,
    value_date,
    amount,
    currency,
    credit_debit_indicator,
    status,
    reversal_indicator,
    counterparty_name,
    counterparty_iban,
    counterparty_agent_bic,
    description,
    remittance_unstructured,
    additional_tx_info,
    bank_transaction_code,
    -- Signed amount: positive = inflow (CRDT), negative = outflow (DBIT)
    CASE
        WHEN credit_debit_indicator = 'CRDT' THEN amount
        ELSE -amount
    END AS signed_amount
FROM {{ source('bronze', 'canonical_transaction') }}
WHERE status = 'BOOK'
