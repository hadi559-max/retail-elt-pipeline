select upper(trim(sku)) as sku, product_name, category, launch_date::date as launch_date, list_price::numeric(10, 2) as list_price
from {{ source('raw', 'erp_products') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_products') }})
