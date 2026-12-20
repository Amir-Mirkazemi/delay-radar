select upper(hub) as hub, city, cast(lat as double) as lat, cast(lon as double) as lon
from {{ source('raw', 'airports') }}
