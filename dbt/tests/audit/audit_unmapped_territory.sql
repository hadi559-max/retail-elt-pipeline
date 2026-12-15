{{ config(severity='warn', tags=['source_audit']) }}
-- Sales whose ship-to address could not be placed in a territory (missing state).
select channel, count(*) as lines, sum(net_revenue) as net_revenue
from {{ ref('fct_sales') }}
where territory_id = 'UNK'
group by 1
