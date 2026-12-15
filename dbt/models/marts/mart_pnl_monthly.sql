-- Monthly P&L lines by territory, category and channel.
select
    sale_month                                  as month,
    territory_id,
    category,
    channel,
    sum(units)                                  as units,
    sum(gross_revenue)                          as gross_revenue,
    sum(discount)                               as discounts,
    sum(net_revenue)                            as net_revenue,
    sum(cogs)                                   as cogs,
    sum(net_revenue) - sum(cogs)                as gross_margin,
    sum(channel_fees)                           as channel_fees,
    sum(contribution)                           as contribution
from {{ ref('fct_sales') }}
group by 1, 2, 3, 4
