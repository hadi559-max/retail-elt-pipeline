-- Revenue bridge, month against same month last year, split into price, volume,
-- mix, new items and lost items, at four levels: total, territory, category, channel.
-- The parts add up exactly to the revenue change (a test checks this).
{% set levels = {'total': "'All'", 'territory': 'territory_id', 'category': 'category', 'channel': 'channel'} %}
{% for level, expr in levels.items() %}
select
    month,
    '{{ level }}'::text as level,
    {{ expr }}::text    as member,
    sum(revenue_py)     as revenue_py,
    sum(revenue_cy)     as revenue_cy,
    sum(revenue_cy) - sum(revenue_py) as revenue_change,
    sum(case when item_status = 'continuing' then (price_cy - price_py) * units_cy else 0 end) as price_effect,
    -- volume: change in total continuing units, valued at last year's average price
    (sum(units_cy) filter (where item_status = 'continuing') - sum(units_py) filter (where item_status = 'continuing'))
        * coalesce(sum(revenue_py) filter (where item_status = 'continuing')
                   / nullif(sum(units_py) filter (where item_status = 'continuing'), 0), 0) as volume_effect,
    -- mix: the rest of the quantity effect, from selling more of higher or lower priced items
    sum(case when item_status = 'continuing' then (units_cy - units_py) * price_py else 0 end)
        - (sum(units_cy) filter (where item_status = 'continuing') - sum(units_py) filter (where item_status = 'continuing'))
          * coalesce(sum(revenue_py) filter (where item_status = 'continuing')
                     / nullif(sum(units_py) filter (where item_status = 'continuing'), 0), 0) as mix_effect,
    sum(case when item_status = 'new' then revenue_cy else 0 end)   as new_items_effect,
    -sum(case when item_status = 'lost' then revenue_py else 0 end) as lost_items_effect
from {{ ref('mart_pvm_items') }}
group by 1, 2, 3
{% if not loop.last %}union all{% endif %}
{% endfor %}
