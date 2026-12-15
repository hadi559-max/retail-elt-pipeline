{{ config(severity='warn', tags=['source_audit']) }}
-- Planted problem: orders change status (returned, cancelled) days after the sale.
-- Staging must keep only the latest version, or revenue is double counted.
select order_id, version_count from {{ ref('stg_store__orders') }} where version_count > 1
