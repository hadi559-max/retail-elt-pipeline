select distributor_id, distributor_name, territory_id
from {{ source('raw', 'erp_distributors') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_distributors') }})
