-- All three sales channels at one grain: one row per sale line, with territory,
-- list price, net price and unit cost resolved for the date of the sale.
with zip as (
    select * from {{ ref('stg_erp__territory_zip_map') }}
),

online as (
    select
        'Online Store'::text            as channel,
        l.order_line_id                 as source_line_id,
        l.order_date                    as sale_date,
        l.sku,
        z.territory_id,
        l.quantity                      as units,
        l.unit_list_price * l.quantity  as gross_revenue,
        l.unit_discount * l.quantity    as discount,
        0::numeric                      as channel_fees
    from {{ ref('stg_store__order_lines') }} l
    left join zip z
        on z.state = l.ship_state and l.ship_zip3 between z.zip3_from and z.zip3_to
    where l.status = 'completed'   -- returned and cancelled orders carry no revenue
),

retail as (
    select
        'Retail'::text                  as channel,
        s.shipment_line_id              as source_line_id,
        s.ship_date                     as sale_date,
        s.sku,
        d.territory_id,
        s.quantity                      as units,
        p.list_price * s.quantity       as gross_revenue,
        (p.list_price - s.unit_price) * s.quantity as discount,
        0::numeric                      as channel_fees
    from {{ ref('stg_distributors__shipments') }} s
    left join {{ ref('stg_erp__distributors') }} d using (distributor_id)
    left join {{ ref('stg_erp__price_history') }} p
        on p.sku = s.sku and s.ship_date >= p.valid_from and s.ship_date < p.valid_to
),

marketplace as (
    select
        'Marketplace'::text             as channel,
        m.settlement_line_id            as source_line_id,
        m.settlement_month              as sale_date,
        m.sku,
        z.territory_id,
        m.units,
        p.list_price * m.units          as gross_revenue,
        p.list_price * m.units - m.gross_sales as discount,
        m.marketplace_fee               as channel_fees
    from {{ ref('stg_marketplace__settlements') }} m
    left join zip z
        on z.state = m.ship_state and m.ship_zip3 between z.zip3_from and z.zip3_to
    left join {{ ref('stg_erp__price_history') }} p
        on p.sku = m.sku and m.settlement_month >= p.valid_from and m.settlement_month < p.valid_to
),

unioned as (
    select * from online
    union all select * from retail
    union all select * from marketplace
)

select
    u.channel || ':' || u.source_line_id                    as sale_line_id,
    u.channel,
    u.source_line_id,
    u.sale_date,
    date_trunc('month', u.sale_date)::date                  as sale_month,
    u.sku,
    coalesce(u.territory_id, 'UNK')                         as territory_id,
    u.units,
    round(u.gross_revenue, 2)                               as gross_revenue,
    round(u.discount, 2)                                    as discount,
    round(u.gross_revenue - u.discount, 2)                  as net_revenue,
    round(c.unit_cost * u.units, 2)                         as cogs,
    u.channel_fees
from unioned u
left join {{ ref('stg_erp__cost_history') }} c
    on c.sku = u.sku and u.sale_date >= c.valid_from and u.sale_date < c.valid_to
