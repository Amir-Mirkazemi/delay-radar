-- A hub's reading for one run is its worst risk across airlines and directions, as on the radar.
select
    hub,
    logged_at_utc,
    max(risk)                                   as worst_risk,
    round_even(max(risk) * 100, 0)::integer     as worst_pct,
    count(*)                                    as readings
from {{ ref('stg_prediction_log') }}
group by hub, logged_at_utc
