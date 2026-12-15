{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: lowercase or missing ship-to states in store orders.
select payload ->> 'order_id' as order_id, payload -> 'customer' ->> 'ship_state' as raw_state
from {{ source('raw', 'store_orders') }}
where coalesce(payload -> 'customer' ->> 'ship_state', '') !~ '^[A-Z]{2}$'
