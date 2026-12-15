select
    upper(trim(sku)) as sku,
    valid_from::date as valid_from,
    coalesce(lead(valid_from::date) over (partition by sku order by valid_from::date), '9999-12-31'::date) as valid_to,
    unit_cost::numeric(10, 2) as unit_cost
from {{ source('raw', 'erp_product_cost_history') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_product_cost_history') }})
