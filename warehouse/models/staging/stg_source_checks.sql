-- One typed row per call to an outside feed. A row with a bad time, an unknown flag or a negative
-- duration is dropped (src/delay_radar/sources.py read() does the same in Python).
select
    try_cast(logged_at_utc as timestamptz)   as logged_at_utc,
    lower(trim(source))                       as source,
    ok = '1'                                  as ok,
    try_cast(seconds as double)               as seconds,
    nullif(trim(error), '')                   as error
from {{ source('raw', 'source_checks') }}
where try_cast(logged_at_utc as timestamptz) is not null
  and trim(source) <> ''
  and ok in ('0', '1')
  and try_cast(seconds as double) >= 0
