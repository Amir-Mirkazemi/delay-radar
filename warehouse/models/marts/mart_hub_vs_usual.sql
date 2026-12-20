-- Each hub's newest reading against the median of the same UTC hour on earlier days. Mirrors
-- src/delay_radar/usual.py: hubs with fewer than `min_days_for_usual` earlier days are left out.
with latest as (
    select * from {{ ref('fct_hub_runs') }}
    qualify row_number() over (partition by hub order by logged_at_utc desc) = 1
),

per_day as (
    select r.hub, r.date_utc, avg(r.worst_pct / 100.0) as mean_risk
    from {{ ref('fct_hub_runs') }} r
    join latest l on r.hub = l.hub and r.hour_utc = l.hour_utc and r.date_utc < l.date_utc
    group by r.hub, r.date_utc
),

usual as (
    select hub, count(*) as days, round_even(median(mean_risk) * 100, 0)::integer as usual_pct
    from per_day group by hub
)

select
    l.hub,
    l.worst_pct                                   as now_pct,
    u.usual_pct,
    u.days,
    l.worst_pct - u.usual_pct                     as change,
    case
        when l.worst_pct - u.usual_pct >  {{ var('same_within_points') }} then 'higher than usual'
        when l.worst_pct - u.usual_pct < -{{ var('same_within_points') }} then 'lower than usual'
        else 'about usual'
    end                                           as word
from latest l
join usual u using (hub)
where u.days >= {{ var('min_days_for_usual') }}
