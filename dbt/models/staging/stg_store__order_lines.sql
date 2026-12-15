select
    o.order_id || '-' || l.ordinality                        as order_line_id,
    o.order_id,
    o.created_at::date                                       as order_date,
    o.status,
    o.ship_state,
    o.ship_zip3,
    upper(trim(l.line ->> 'sku'))                            as sku,
    (l.line ->> 'quantity')::int                             as quantity,
    (l.line ->> 'unit_list_price')::numeric(10, 2)           as unit_list_price,
    (l.line ->> 'unit_discount')::numeric(10, 2)             as unit_discount
from {{ ref('stg_store__orders') }} o
cross join lateral jsonb_array_elements(o.lines) with ordinality as l(line, ordinality)
