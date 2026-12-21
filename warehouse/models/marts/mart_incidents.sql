-- Every incident, newest first, with its length. Open incidents have no `minutes` yet.
select
    opened_utc,
    closed_utc,
    minutes,
    closed_utc is null as is_open,
    problems
from {{ ref('stg_incidents') }}
order by opened_utc desc
