select state, zip3_from, zip3_to, territory_id
from {{ source('raw', 'erp_territory_zip_map') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_territory_zip_map') }})
