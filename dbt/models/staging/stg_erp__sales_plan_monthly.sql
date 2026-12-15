select to_date(month, 'YYYY-MM') as month, territory_id, category, channel,
       plan_units::numeric as plan_units, plan_net_revenue::numeric(14, 2) as plan_net_revenue
from {{ source('raw', 'erp_sales_plan_monthly') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'erp_sales_plan_monthly') }})
