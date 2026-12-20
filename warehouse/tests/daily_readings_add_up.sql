-- Every clean reading must be counted exactly once in the daily rollup.
select 'mismatch' as problem
from (select sum(readings) as in_mart from {{ ref('mart_daily_hub') }}) m
cross join (select count(*) as in_stg from {{ ref('stg_prediction_log') }}) s
where m.in_mart <> s.in_stg
