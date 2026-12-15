-- Revenue in the fact table must equal the marketplace settlement report to the cent.
with fact as (
    select sale_month as month, sum(net_revenue) as v from {{ ref('fct_sales') }} where channel = 'Marketplace' group by 1
),
src as (
    select settlement_month as month, sum(gross_sales) as v from {{ ref('stg_marketplace__settlements') }} group by 1
)
select coalesce(f.month, s.month) as month, f.v as fact_revenue, s.v as settlement_revenue
from fact f full outer join src s using (month)
where abs(coalesce(f.v, 0) - coalesce(s.v, 0)) > 0.01
