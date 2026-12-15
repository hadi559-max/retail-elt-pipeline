{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: a distributor re-sends a month's file under a new name.
select sha256, string_agg(source_key, ' | ' order by source_key) as files, count(*) as copies
from {{ source('raw', '_load_manifest') }}
group by sha256
having count(*) > 1
