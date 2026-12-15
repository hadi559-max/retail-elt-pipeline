-- Distributor sell-in. Partners sometimes re-send a whole month's file under a
-- new name; the same document line then appears twice. Keep the first load.
with typed as (
    select
        ship_date::date                         as ship_date,
        upper(trim(distributor_id))             as distributor_id,
        upper(trim(sku))                        as sku,
        quantity::int                           as quantity,
        {{ to_money('unit_price') }}            as unit_price,
        upper(trim(doc_type))                   as doc_type,
        trim(doc_no)                            as doc_no,
        _source_key,
        _loaded_at
    from {{ source('raw', 'distributor_shipments') }}
)
select
    md5(distributor_id || '|' || doc_no || '|' || sku) as shipment_line_id,
    ship_date, distributor_id, sku, quantity, unit_price, doc_type, doc_no, _source_key
from (
    select *, row_number() over (partition by distributor_id, doc_no, sku order by _loaded_at, _source_key) as copy_no
    from typed
) t
where copy_no = 1
