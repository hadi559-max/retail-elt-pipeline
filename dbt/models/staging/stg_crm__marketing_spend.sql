select to_date(month, 'YYYY-MM') as month, marketing_channel, spend_usd::numeric(14, 2) as spend_usd
from {{ source('raw', 'crm_marketing_spend') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'crm_marketing_spend') }})
