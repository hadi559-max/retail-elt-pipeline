-- Days of supply at month end: stock on hand against the next month's sales pace.
with stock as (
    select snapshot_date, date_trunc('month', snapshot_date)::date as month, sku, sum(on_hand_units) as on_hand_units
    from {{ ref('stg_wms__inventory') }}
    group by 1, 2, 3
),
sales as (
    select sale_month as month, sku, sum(units) as units
    from {{ ref('fct_sales') }}
    group by 1, 2
)
select
    s.snapshot_date,
    s.sku,
    p.category,
    s.on_hand_units,
    n.units as next_month_units,
    round(s.on_hand_units / nullif(n.units / 30.0, 0), 1) as days_of_supply
from stock s
left join sales n on n.sku = s.sku and n.month = (s.month + interval '1 month')::date
left join {{ ref('dim_product') }} p on p.sku = s.sku
