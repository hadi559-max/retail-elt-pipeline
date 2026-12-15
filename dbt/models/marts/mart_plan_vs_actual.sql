select
    coalesce(a.month, p.month) as month,
    coalesce(a.territory_id, p.territory_id) as territory_id,
    coalesce(a.category, p.category) as category,
    coalesce(a.channel, p.channel) as channel,
    coalesce(a.net_revenue, 0) as net_revenue,
    p.plan_net_revenue,
    coalesce(a.net_revenue, 0) - coalesce(p.plan_net_revenue, 0) as variance_to_plan
from {{ ref('mart_pnl_monthly') }} a
full outer join {{ ref('stg_erp__sales_plan_monthly') }} p
    on p.month = a.month and p.territory_id = a.territory_id and p.category = a.category and p.channel = a.channel
where coalesce(a.month, p.month) <= (select max(month) from {{ ref('mart_pnl_monthly') }})
