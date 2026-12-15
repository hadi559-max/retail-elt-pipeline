-- One row per order version. The API's overlapping pages send some versions
-- twice; keep one copy of each (order_id, updated_at).
with src as (
    select
        payload,
        _source_key,
        _loaded_at,
        row_number() over (
            partition by payload ->> 'order_id', payload ->> 'updated_at'
            order by _loaded_at, _source_key
        ) as copy_no
    from {{ source('raw', 'store_orders') }}
)
select
    payload ->> 'order_id'                                  as order_id,
    (payload ->> 'created_at')::timestamptz                 as created_at,
    (payload ->> 'updated_at')::timestamptz                 as updated_at,
    lower(payload ->> 'status')                             as status,
    payload -> 'customer' ->> 'customer_id'                 as customer_id,
    nullif(upper(trim(payload -> 'customer' ->> 'ship_state')), '') as ship_state,
    payload -> 'customer' ->> 'ship_zip3'                   as ship_zip3,
    (payload ->> 'shipping_fee')::numeric(10, 2)            as shipping_fee,
    payload -> 'lines'                                      as lines,
    _source_key
from src
where copy_no = 1
