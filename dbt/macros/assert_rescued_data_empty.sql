{% macro test_assert_rescued_data_empty(model, column_name) %}
-- Fails if Auto Loader's _rescued_data column contains any non-null values.
-- Non-null rescued data means the incoming XML had fields not in the Auto Loader schema,
-- indicating unexpected schema drift that warrants investigation.
SELECT *
FROM {{ model }}
WHERE {{ column_name }} IS NOT NULL
{% endmacro %}
