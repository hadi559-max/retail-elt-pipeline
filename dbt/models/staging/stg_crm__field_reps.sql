select rep_id, rep_name, territory_id, hire_date::date as hire_date, nullif(exit_date, '')::date as exit_date
from {{ source('raw', 'crm_field_reps') }}
where _loaded_at = (select max(_loaded_at) from {{ source('raw', 'crm_field_reps') }})
