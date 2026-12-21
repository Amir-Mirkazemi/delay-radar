-- Every clean source check must be counted exactly once in the daily reliability table.
select 'mismatch' as problem
from (select sum(checks) as in_mart, sum(ok_checks) as ok_in_mart from {{ ref('mart_source_reliability') }}) m
cross join (select count(*) as in_stg, count(*) filter (where ok) as ok_in_stg from {{ ref('stg_source_checks') }}) s
where m.in_mart <> s.in_stg or m.ok_in_mart <> s.ok_in_stg
