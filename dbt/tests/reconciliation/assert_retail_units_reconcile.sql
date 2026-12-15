-- Retail units in the fact table must equal distributor shipments after de-duplication.
select
    (select sum(units) from {{ ref('fct_sales') }} where channel = 'Retail') as fact_units,
    (select sum(quantity) from {{ ref('stg_distributors__shipments') }}) as shipped_units
where (select sum(units) from {{ ref('fct_sales') }} where channel = 'Retail')
   <> (select sum(quantity) from {{ ref('stg_distributors__shipments') }})
