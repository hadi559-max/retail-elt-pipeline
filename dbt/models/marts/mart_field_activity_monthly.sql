-- Field force activity against retail sell-in, per territory and month.
with calls as (
    select date_trunc('month', c.call_date)::date as month, r.territory_id,
           count(*) as calls, count(distinct c.rep_id) as active_reps
    from {{ ref('stg_crm__field_calls') }} c
    join {{ ref('stg_crm__field_reps') }} r using (rep_id)
    group by 1, 2
),
retail as (
    select sale_month as month, territory_id, sum(units) as retail_units, sum(net_revenue) as retail_net_revenue
    from {{ ref('fct_sales') }}
    where channel = 'Retail'
    group by 1, 2
)
select
    coalesce(r.month, c.month) as month,
    coalesce(r.territory_id, c.territory_id) as territory_id,
    coalesce(c.calls, 0) as calls,
    coalesce(c.active_reps, 0) as active_reps,
    coalesce(r.retail_units, 0) as retail_units,
    coalesce(r.retail_net_revenue, 0) as retail_net_revenue,
    round(r.retail_net_revenue / nullif(c.calls, 0), 2) as revenue_per_call
from retail r
full outer join calls c on c.month = r.month and c.territory_id = r.territory_id
