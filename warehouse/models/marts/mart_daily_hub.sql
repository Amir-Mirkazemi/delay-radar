-- One row per UTC day and hub. Mirrors `python -m delay_radar.log_export` (daily.csv), which is
-- tested against this model, so the Python tool and the warehouse cannot quietly disagree.
select
    cast(logged_at_utc at time zone 'UTC' as date)                       as date_utc,
    hub,
    count(distinct logged_at_utc)                                        as runs,
    count(*)                                                             as readings,
    round(avg(risk) * 100, 1)                                            as mean_pct,
    round(max(risk) * 100, 1)                                            as max_pct,
    round(avg(case when risk >= 0.30 then 1.0 else 0.0 end) * 100, 1)    as share_high_pct
from {{ ref('stg_prediction_log') }}
group by 1, 2
