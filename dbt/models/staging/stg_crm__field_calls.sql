select
    md5(_source_key || '|' || row_number() over (partition by _source_key order by call_date, rep_id, account_id)) as call_id,
    call_date::date as call_date,
    rep_id,
    account_id,
    call_type,
    outcome
from {{ source('raw', 'crm_field_calls') }}
