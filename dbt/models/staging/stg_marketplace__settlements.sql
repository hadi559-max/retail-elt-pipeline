-- Marketplace settlement lines. Money arrives as text with "$" and thousands
-- separators, and some SKUs carry trailing spaces.
select
    md5(_source_key || '|' || seller_sku || '|' || coalesce(ship_state, '') || '|' || coalesce(ship_zip3, '')) as settlement_line_id,
    to_date(settlement_month, 'YYYY-MM')        as settlement_month,
    upper(trim(seller_sku))                     as sku,
    nullif(upper(trim(ship_state)), '')         as ship_state,
    ship_zip3,
    units_sold::int                             as units,
    {{ to_money('item_price') }}                as unit_price,
    {{ to_money('gross_sales') }}               as gross_sales,
    {{ to_money('marketplace_fee') }}           as marketplace_fee,
    _source_key
from {{ source('raw', 'marketplace_settlements') }}
