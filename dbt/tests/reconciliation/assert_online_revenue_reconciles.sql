-- Online revenue must equal completed order lines in the store API data.
select
    (select sum(net_revenue) from {{ ref('fct_sales') }} where channel = 'Online Store') as fact_revenue,
    (select sum((unit_list_price - unit_discount) * quantity) from {{ ref('stg_store__order_lines') }} where status = 'completed') as api_revenue
where abs(
    (select sum(net_revenue) from {{ ref('fct_sales') }} where channel = 'Online Store')
  - (select sum((unit_list_price - unit_discount) * quantity) from {{ ref('stg_store__order_lines') }} where status = 'completed')
) > 0.01
