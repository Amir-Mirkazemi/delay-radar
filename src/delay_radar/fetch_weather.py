"""Download one year of hourly weather for every hub in config.yaml."""
import time
from delay_radar.config import load_config, hubs
from delay_radar.ingest import iem

if __name__ == "__main__":
    for h in hubs(load_config()):
        p = iem.fetch(h, "2025-08-31", "2026-09-02")  # one day of padding each side for time zones
        print(h, "->", p, f"{p.stat().st_size / 1e6:.1f} MB")
        time.sleep(5)  # IEM rate-limits by IP
