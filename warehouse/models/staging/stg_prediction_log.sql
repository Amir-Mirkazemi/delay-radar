-- One clean row per reading. The raw table keeps every column as text, exactly as the CSV had it,
-- so cleaning happens here and is visible: a row with a bad time, hub, direction or risk is dropped
-- (src/delay_radar/history.py does the same in Python) and a repeated reading keeps its last copy.
with typed as (
    select
        try_cast(logged_at_utc as timestamptz)                    as logged_at_utc,
        upper(trim(hub))                                          as hub,
        trim(airline)                                             as airline,
        lower(trim(direction))                                    as direction,
        try_cast(risk as double)                                  as risk,
        row_number() over ()                                      as source_row
    from {{ source('raw', 'prediction_log') }}
),

valid as (
    select * from typed
    where logged_at_utc is not null
      and hub <> '' and airline <> ''
      and direction in ('departure', 'arrival')
      and risk between 0 and 1
),

ranked as (
    select *,
        row_number() over (
            partition by logged_at_utc, hub, airline, direction
            order by source_row desc
        ) as copy_rank
    from valid
)

select logged_at_utc, hub, airline, direction, risk
from ranked
where copy_rank = 1
