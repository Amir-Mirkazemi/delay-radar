select
    r.hub,
    a.city,
    r.logged_at_utc,
    cast(r.logged_at_utc at time zone 'UTC' as date)         as date_utc,
    extract(hour from r.logged_at_utc at time zone 'UTC')    as hour_utc,
    r.worst_pct,
    {{ risk_level('r.worst_pct') }}                          as level,
    r.readings
from {{ ref('int_hub_runs') }} r
left join {{ ref('stg_airports') }} a using (hub)
