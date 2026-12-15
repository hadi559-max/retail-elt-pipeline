{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: one distributor renamed ship_date to ship_dt. The loader maps
-- it back; this lists every file whose header differed from the usual one.
with headers as (
    select target_table, source_columns, count(*) as files
    from {{ source('raw', '_load_manifest') }}
    where source_columns is not null
    group by 1, 2
),
usual as (
    select distinct on (target_table) target_table, source_columns
    from headers order by target_table, files desc
)
select m.source_key, m.source_columns as header, u.source_columns as usual_header
from {{ source('raw', '_load_manifest') }} m
join usual u using (target_table)
where m.source_columns <> u.source_columns
