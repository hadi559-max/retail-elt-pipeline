select sku, product_name, category, launch_date, list_price as current_list_price
from {{ ref('stg_erp__products') }}
