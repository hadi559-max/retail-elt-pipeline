-- 'UNK' holds sales whose ship-to address could not be placed in a territory,
-- so they still count in company totals and show up in data-quality checks.
select territory_id, territory_name, region from {{ ref('stg_erp__territories') }}
union all
select 'UNK', 'Unmapped address', 'Unknown'
