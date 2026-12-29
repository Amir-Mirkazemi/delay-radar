# The read-only API

`make api` serves `src/delay_radar/api.py` at http://localhost:8000 (interactive docs at `/docs`). It never scores
anything: it hands back the files the live build already published, cached for a minute. The exact shapes are in
[openapi.json](openapi.json), which a test keeps in step with the code.

A risk is the chance that a typical flight of an airline leaves or arrives 15 or more minutes late, from a
weather-only model. It is a gauge, not a verdict for one flight.

## Endpoints

| Path | What it answers |
| --- | --- |
| `/` | Where to start: the docs link and the main endpoints. |
| `/livez` | Is this process up? Reads nothing. |
| `/health` | Is the data behind the numbers healthy? |
| `/v1/summary` | The outlook sentence, the network average and the highest reading. |
| `/v1/network` | Average, how many readings are in each band, and the calmest reading. |
| `/v1/movers` | The biggest rises and falls in the last three hours; `?n=` says how many (1 to 10). |
| `/v1/bands` | Where Low, Moderate and High start. |
| `/v1/hubs` | Every hub's worst reading. `?level=High` keeps one band; `?sort=risk` puts the highest first; `?min_pct=20` keeps hubs at 20% or more. |
| `/v1/compare?hubs=ATL,SEA` | Two to five hubs side by side, with the highest, the lowest and the gap. |
| `/v1/hubs/{hub}` | One hub in full: airlines, what-if answers, usual comparison and 24 hours. |
| `/v1/hubs/{hub}/airlines` | Each airline at the hub, departure and arrival, without the trend. |
| `/v1/hubs/{hub}/readings` | The logged readings behind that day. `?airline=Delta` keeps one airline and `?hours=6` the newest six hours. |
| `/v1/streaks` | How long each hub has been in its current band, longest first. |
| `/v1/hubs/{hub}/streak` | The same for one hub. 404 when the log has no runs for it. |
| `/v1/hubs/{hub}/usual` | Is the number high for this time of day? 404 until three earlier days exist. |
| `/v1/hubs/{hub}/what-if` | The model's answer for made-up weather. Not a forecast. |
| `/v1/hubs/{hub}/week` | The last seven days from the page's own log. |
| `/v1/hubs/{hub}/daily` | Daily history from the warehouse (needs `make warehouse`). |
| `/v1/sources` | How reliable the weather and FAA feeds were over 7 days. |
| `/v1/incidents` | The last ten times the data was unhealthy. |
| `/v1/slo` | Did the page stay fresh? |
| `/v1/model` | The model's metrics and checksum. |
| `/v1/version` | Which build and which model file. |

## Behaviour that is the same everywhere

- A hub is a 3-letter airport code in any case. Anything else is a 422, and an unknown hub is a 404.
- Good answers carry `Cache-Control: public, max-age=60` and an `ETag`; send `If-None-Match` to get a 304.
  Errors say `no-store`.
- Every response has an `X-Request-ID`. A short id you send is kept; anything else is replaced.
- Every response has a `Link` header naming `/docs` (`service-doc`) and `/openapi.json` (`service-desc`).
- Every response, including a 304 and an error, says `X-Content-Type-Options: nosniff`. A 503 also says `Retry-After: 60`.
- Browser access is off until `DELAY_RADAR_CORS_ORIGINS` names who may call.
- Set `DELAY_RADAR_SITE` to a folder to serve a local build instead of the public page.

## Try it

```
curl -s localhost:8000/v1/hubs?sort=risk
curl -s "localhost:8000/v1/compare?hubs=ATL,SEA,LAS"
curl -s localhost:8000/v1/hubs/SEA/what-if
```
