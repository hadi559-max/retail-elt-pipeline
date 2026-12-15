{% snapshot snap_product_prices %}
{{ config(target_schema='snapshots', unique_key='sku', strategy='check', check_cols=['list_price', 'product_name', 'category']) }}
-- Type 2 history of the product master: every list price change keeps the old row with valid_from and valid_to.
select sku, product_name, category, list_price from {{ ref('stg_erp__products') }}
{% endsnapshot %}
