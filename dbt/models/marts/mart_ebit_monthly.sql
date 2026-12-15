-- Company EBIT bridge inputs per month, actual against plan.
with sales as (
    select month, sum(net_revenue) as net_revenue, sum(cogs) as cogs, sum(channel_fees) as channel_fees
    from {{ ref('mart_pnl_monthly') }}
    group by 1
),
opex as (
    select
        month,
        sum(amount_usd) filter (where department = 'Field Sales')          as opex_field_sales,
        sum(amount_usd) filter (where department = 'Marketing')            as opex_marketing,
        sum(amount_usd) filter (where department = 'Freight & Logistics')  as opex_freight,
        sum(amount_usd) filter (where department = 'General & Admin')      as opex_g_and_a,
        sum(amount_usd)                                                     as opex_total
    from {{ ref('stg_erp__opex_monthly') }}
    group by 1
),
plan as (
    select month, sum(plan_net_revenue) as plan_net_revenue
    from {{ ref('stg_erp__sales_plan_monthly') }}
    group by 1
),
opex_plan as (
    select month, sum(plan_amount_usd) as plan_opex_total
    from {{ ref('stg_erp__opex_plan_monthly') }}
    group by 1
)
select
    s.month,
    s.net_revenue,
    s.cogs,
    s.net_revenue - s.cogs                                      as gross_margin,
    round((s.net_revenue - s.cogs) / nullif(s.net_revenue, 0), 4) as gross_margin_pct,
    s.channel_fees,
    o.opex_field_sales, o.opex_marketing, o.opex_freight, o.opex_g_and_a, o.opex_total,
    s.net_revenue - s.cogs - s.channel_fees - coalesce(o.opex_total, 0) as ebit,
    p.plan_net_revenue,
    op.plan_opex_total
from sales s
left join opex o using (month)
left join plan p using (month)
left join opex_plan op using (month)
