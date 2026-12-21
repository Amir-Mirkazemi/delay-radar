-- One typed row per incident. `closed_utc` is null while it is open; `minutes` is null until it closes.
with typed as (
    select
        try_cast(opened_utc as timestamptz)                       as opened_utc,
        try_cast(nullif(trim(closed_utc), '') as timestamptz)     as closed_utc,
        nullif(trim(problems), '')                                 as problems
    from {{ source('raw', 'incidents') }}
)

select
    opened_utc,
    closed_utc,
    round(date_diff('second', opened_utc, closed_utc) / 60.0, 1)  as minutes,
    problems
from typed
where opened_utc is not null
