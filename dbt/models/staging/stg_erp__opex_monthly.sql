select to_date(month, 'YYYY-MM') as month, department, amount_usd::numeric(14, 2) as amount_usd
from {{ source('raw', 'erp_opex_monthly') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_opex_monthly') }})
