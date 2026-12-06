from delay_radar.ingest import iem

CSV = """station,valid,tmpf,vsby,sknt,gust,p01i,skyl1,wxcodes
ATL,2026-08-01 19:00,85,10,8,,0,,
ATL,2026-08-01 19:30,82,2,22,35,0.12,1500,+TSRA
ATL,2026-08-01 20:00,80,10,5,,0,,
"""


def test_hourly_takes_worst_case_and_uses_local_time():
    h = iem.hourly(CSV, "ATL")  # ATL is UTC-4 in August: 19:xx UTC = 15:xx local
    row = h[h.sched_hour == 15].iloc[0]
    assert row.thunder == 1 and row.vis_mi == 2 and row.gust_kt == 35 and row.ceiling_ft == 1500
    assert round(row.precip_in, 2) == 0.12
    assert h[h.sched_hour == 16].iloc[0].thunder == 0
