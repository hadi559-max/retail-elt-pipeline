{# Turn text like "$1,234.56", "1234.56" or "" into numeric. #}
{% macro to_money(col) -%}
    nullif(regexp_replace(trim({{ col }}), '[$,\s]', '', 'g'), '')::numeric(14, 2)
{%- endmacro %}
