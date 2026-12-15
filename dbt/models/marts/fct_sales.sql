select
    s.*,
    p.category,
    round(s.net_revenue - coalesce(s.cogs, 0) - s.channel_fees, 2) as contribution
from {{ ref('int_sales__unioned') }} s
left join {{ ref('dim_product') }} p using (sku)
