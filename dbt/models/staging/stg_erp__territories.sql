select territory_id, territory_name, region
from {{ source('raw', 'erp_territories') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_territories') }})
