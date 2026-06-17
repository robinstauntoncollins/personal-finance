{{
  config(
    materialized = 'incremental',
    incremental_strategy = 'merge',
    unique_key = 'category_name',
    contract = {'enforced': true}
  )
}}

WITH seed AS (
    SELECT DISTINCT
        category_name,
        priority
    FROM {{ ref('category_rules') }}
)

SELECT
    MD5(category_name)      AS category_sk,
    category_name,
    ROW_NUMBER() OVER (ORDER BY priority ASC)   AS sort_order,
    TRUE                    AS is_active,
    current_timestamp()     AS dbt_updated_at
FROM seed
