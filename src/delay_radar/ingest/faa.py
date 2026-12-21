"""FAA NAS status (no key). Only airports with an active problem appear,
so 'absent' must be treated as 'normal operations', not as missing data."""
import xml.etree.ElementTree as ET
from delay_radar.ingest.http import get_text
from delay_radar.ingest.raw import save_raw

URL = "https://nasstatus.faa.gov/api/airport-status-information"


def fetch() -> str:
    text = get_text(URL, tries=5, wait=5.0)
    save_raw("faa", "nas", text)
    return text


def parse(xml_text: str) -> list[dict]:
    """Schema-tolerant: for each Delay_type block, take every descendant that has
    an ARPT child as one event, and keep its other child fields as-is."""
    root = ET.fromstring(xml_text)
    update = (root.findtext("Update_Time") or "").strip()
    events = []
    for dt in root.iter("Delay_type"):
        kind = (dt.findtext("Name") or "").strip()
        for el in dt.iter():
            arpt = el.findtext("ARPT")
            if arpt:
                fields = {c.tag: (c.text or "").strip() for c in el if c.tag != "ARPT"}
                ev = {"update_time": update, "delay_type": kind, "airport": arpt.strip(), **fields}
                ev["affects_airlines"] = affects_airlines(kind, fields.get("Reason", ""))
                events.append(ev)
    return events


# Real feed contains long-running closures that only restrict general aviation
# (e.g. 'AD AP CLSD TO NON SKED TRANSIENT GA ACFT') or VTOL aircraft. They do not
# delay airline flights, so they must not count as a delay signal.
NON_COMMERCIAL_MARKERS = ("TRANSIENT GA", "VTOL", "NON SKED")


def affects_airlines(delay_type: str, reason: str) -> bool:
    if delay_type == "Airport Closures":
        return not any(m in reason.upper() for m in NON_COMMERCIAL_MARKERS)
    return True
