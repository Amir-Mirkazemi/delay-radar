-- One row per UTC day and feed: how many calls, how many worked and how slow the slowest was.
-- Tested against src/delay_radar/sources.py summary(), so the SQL and the Python agree.
select
    cast(logged_at_utc at time zone 'UTC' as date)           as date_utc,
    source,
    count(*)                                                  as checks,
    count(*) filter (where ok)                                as ok_checks,
    round(100.0 * count(*) filter (where ok) / count(*), 1)   as uptime_pct,
    round(max(seconds), 1)                                    as slowest_seconds,
    max(logged_at_utc) filter (where not ok)                  as last_failure_utc
from {{ ref('stg_source_checks') }}
group by 1, 2
