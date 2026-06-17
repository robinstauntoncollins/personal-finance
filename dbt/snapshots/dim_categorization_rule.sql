{% snapshot dim_categorization_rule %}

{{
    config(
        target_schema = 'silver',
        unique_key = "category_name || '|' || pattern",
        strategy = 'check',
        check_cols = ['category_name', 'pattern', 'priority']
    )
}}

SELECT
    category_name,
    pattern,
    priority
FROM {{ ref('category_rules') }}

{% endsnapshot %}
