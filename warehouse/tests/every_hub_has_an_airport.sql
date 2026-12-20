-- A hub in the log with no city and coordinates would show up on the page without a map position.
select distinct hub from {{ ref('stg_prediction_log') }}
where hub not in (select hub from {{ ref('stg_airports') }})
