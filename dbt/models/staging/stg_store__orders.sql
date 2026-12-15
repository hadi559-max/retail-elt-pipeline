-- Current state of each order: its latest version. A return or cancellation
-- arrives later as a newer version of the same order.
select *
from (
    select
        v.*,
        row_number() over (partition by order_id order by updated_at desc) as version_rank,
        count(*) over (partition by order_id) as version_count
    from {{ ref('stg_store__order_versions') }} v
) x
where version_rank = 1
