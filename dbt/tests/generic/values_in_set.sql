{# Fails for rows whose column value is outside the allowed set (nulls ignored). Like accepted_values, but quiet about nulls. #}
{% test valid_us_state(model, column_name) %}
select {{ column_name }} as bad_value, count(*) as n
from {{ model }}
where {{ column_name }} is not null
  and {{ column_name }} not in (select state from {{ ref('stg_erp__territory_zip_map') }})
group by 1
{% endtest %}
