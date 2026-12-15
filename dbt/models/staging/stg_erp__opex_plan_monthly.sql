select to_date(month, 'YYYY-MM') as month, department, plan_amount_usd::numeric(14, 2) as plan_amount_usd
from {{ source('raw', 'erp_opex_plan_monthly') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_opex_plan_monthly') }})
