select name as airline, upper(hub) as hub, upper(bts_code) as bts_code
from {{ source('raw', 'airlines') }}
