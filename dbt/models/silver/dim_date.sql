{{
  config(
    materialized = 'table',
    contract = {'enforced': true}
  )
}}

WITH spine AS (
    {{ dbt_utils.date_spine(
        datepart = "day",
        start_date = "cast('2017-01-01' as date)",
        end_date   = "cast('2031-01-01' as date)"
    ) }}
)

SELECT
    date_day                                                AS date_sk,
    date_day                                                AS full_date,
    YEAR(date_day)                                          AS year,
    MONTH(date_day)                                         AS month,
    DATE_FORMAT(date_day, 'MMMM')                          AS month_name,
    QUARTER(date_day)                                       AS quarter,
    CONCAT('Q', QUARTER(date_day))                          AS quarter_name,
    WEEKOFYEAR(date_day)                                    AS week_number,
    -- ISO week day: Monday=1 ... Sunday=7
    -- Spark DAYOFWEEK: Sunday=1 ... Saturday=7 → remap
    CASE DAYOFWEEK(date_day)
        WHEN 1 THEN 7  -- Sunday
        WHEN 2 THEN 1  -- Monday
        WHEN 3 THEN 2
        WHEN 4 THEN 3
        WHEN 5 THEN 4
        WHEN 6 THEN 5
        WHEN 7 THEN 6  -- Saturday
    END                                                     AS day_of_week,
    DATE_FORMAT(date_day, 'EEEE')                           AS day_name,
    DAYOFWEEK(date_day) IN (1, 7)                           AS is_weekend,
    DAY(date_day) = 1                                       AS is_month_start,
    date_day = LAST_DAY(date_day)                           AS is_month_end
FROM spine
