{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: marketplace money columns arrive as "$1,234.56" and some SKUs have trailing spaces.
select _source_key, seller_sku, item_price, gross_sales
from {{ source('raw', 'marketplace_settlements') }}
where gross_sales !~ '^-?[0-9]+(\.[0-9]+)?$' or seller_sku <> trim(seller_sku)
