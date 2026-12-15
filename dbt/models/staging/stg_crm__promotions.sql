select promo_id, promo_name, category, channel, start_date::date as start_date, end_date::date as end_date,
       discount_pct::numeric(5, 3) as discount_pct, nullif(territory_id, '') as territory_id
from {{ source('raw', 'crm_promotions') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'crm_promotions') }})
