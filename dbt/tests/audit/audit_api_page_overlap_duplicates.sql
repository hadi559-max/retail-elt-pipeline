{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: the store API repeats a record at each page boundary.
-- Raw keeps every copy; staging keeps one. This audit shows how many arrived.
select payload ->> 'order_id' as order_id, payload ->> 'updated_at' as updated_at, count(*) as copies
from {{ source('raw', 'store_orders') }}
group by 1, 2
having count(*) > 1
