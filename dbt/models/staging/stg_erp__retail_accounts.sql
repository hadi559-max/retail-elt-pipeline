select account_id, account_name, distributor_id, territory_id, state
from {{ source('raw', 'erp_retail_accounts') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_retail_accounts') }})
