select snapshot_date::date as snapshot_date, warehouse, upper(trim(sku)) as sku, on_hand_units::int as on_hand_units
from {{ source('raw', 'wms_inventory') }}
