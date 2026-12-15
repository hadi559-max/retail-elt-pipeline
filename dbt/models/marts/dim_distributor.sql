select d.distributor_id, d.distributor_name, d.territory_id, t.territory_name
from {{ ref('stg_erp__distributors') }} d
left join {{ ref('stg_erp__territories') }} t using (territory_id)
