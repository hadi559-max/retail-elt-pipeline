-- Price-volume-mix inputs: each SKU x channel x territory, this month against the
-- same month last year. Revenue and margin per unit for both periods.
{% set grain = ['sku', 'category', 'channel', 'territory_id'] %}
with monthly as (
    select sale_month as month, {{ grain | join(', ') }},
           sum(units) as units, sum(net_revenue) as revenue, sum(net_revenue - coalesce(cogs, 0) - channel_fees) as margin
    from {{ ref('fct_sales') }}
    group by {{ range(1, grain | length + 2) | join(', ') }}
    having sum(units) > 0
),
paired as (
    select
        coalesce(cur.month, (prev.month + interval '1 year')::date) as month,
        {% for g in grain %}coalesce(cur.{{ g }}, prev.{{ g }}) as {{ g }},{% endfor %}
        coalesce(prev.units, 0)   as units_py,
        coalesce(cur.units, 0)    as units_cy,
        coalesce(prev.revenue, 0) as revenue_py,
        coalesce(cur.revenue, 0)  as revenue_cy,
        coalesce(prev.margin, 0)  as margin_py,
        coalesce(cur.margin, 0)   as margin_cy
    from monthly cur
    full outer join monthly prev
        on prev.month = (cur.month - interval '1 year')::date
        {% for g in grain %}and prev.{{ g }} = cur.{{ g }} {% endfor %}
)
select
    *,
    case when units_py > 0 and units_cy > 0 then 'continuing'
         when units_cy > 0 then 'new'
         else 'lost' end                                   as item_status,
    revenue_py / nullif(units_py, 0)                       as price_py,
    revenue_cy / nullif(units_cy, 0)                       as price_cy,
    margin_py / nullif(units_py, 0)                        as unit_margin_py,
    margin_cy / nullif(units_cy, 0)                        as unit_margin_cy
from paired
where month <= (select max(sale_month) from {{ ref('fct_sales') }})
  and month >= (select min(sale_month) + interval '1 year' from {{ ref('fct_sales') }})
