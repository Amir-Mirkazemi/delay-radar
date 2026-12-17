"""One small place for 'GET it, and try again if the server hiccups'.

The live job runs every 30 minutes. A single dropped connection or a 503 from a weather
server should cost a few seconds of waiting, not a whole run. Client errors (404, 400) are
not retried: asking again will not change the answer.
"""
import time

import requests

RETRY_STATUS = frozenset({429, 500, 502, 503, 504})


def get_text(url: str, params: dict | None = None, timeout: float = 30, tries: int = 3,
             wait: float = 2.0, get=requests.get, sleep=time.sleep) -> str:
    """Return the response body, retrying connection errors, timeouts and 429/5xx.

    Waits `wait`, then 2x, 4x ... between tries. Raises the last error when every try fails."""
    if tries < 1:
        raise ValueError("tries must be at least 1")
    for attempt in range(1, tries + 1):
        try:
            r = get(url, params=params, timeout=timeout)
            if r.status_code in RETRY_STATUS and attempt < tries:
                sleep(wait * 2 ** (attempt - 1))
                continue
            r.raise_for_status()
            return r.text
        except (requests.ConnectionError, requests.Timeout):
            if attempt == tries:
                raise
            sleep(wait * 2 ** (attempt - 1))
    raise AssertionError("unreachable")  # pragma: no cover
