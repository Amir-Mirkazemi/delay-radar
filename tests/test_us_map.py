import re

from delay_radar import us_map as m
from delay_radar.config import load_config


def hubs():
    cfg = load_config()
    return {h: m.project(v["lat"], v["lon"]) for h, v in cfg["airports"].items()}


def test_every_outline_point_lands_inside_the_drawing_box_with_the_padding():
    for lon, lat in m.OUTLINE:
        x, y = m.project(lat, lon)
        assert m.PAD - 0.2 <= x <= m.WIDTH - m.PAD + 0.2 and m.PAD - 0.2 <= y <= m.HEIGHT - m.PAD + 0.2


def test_the_map_fills_the_box_in_one_direction():
    xs = [m.project(lat, lon)[0] for lon, lat in m.OUTLINE]
    ys = [m.project(lat, lon)[1] for lon, lat in m.OUTLINE]
    assert min(xs) < m.PAD + 1 and max(xs) > m.WIDTH - m.PAD - 1 or min(ys) < m.PAD + 1 and max(ys) > m.HEIGHT - m.PAD - 1


def test_east_is_right_and_north_is_up():
    h = hubs()
    assert h["SEA"][0] < h["LAS"][0] < h["DFW"][0] < h["ATL"][0]          # west to east
    assert h["SEA"][1] < h["LAS"][1] and h["SEA"][1] < h["ATL"][1] < h["IAH"][1]   # Seattle is the most northern
    assert h["IAH"][1] > h["DFW"][1]                                       # Houston is south of Dallas


def test_every_hub_falls_inside_the_outline():
    for hub, (x, y) in hubs().items():
        assert m.contains(x, y), hub


def test_points_clearly_outside_are_not_inside():
    assert not m.contains(*m.project(50.5, -100))      # Canada
    assert not m.contains(*m.project(27.0, -90))       # Gulf of Mexico
    assert not m.contains(*m.project(38, -66))         # Atlantic


def test_known_landmarks_are_inside():
    for lat, lon in [(39.8, -98.6), (41.9, -87.6), (35.1, -106.6), (44.0, -120.5), (28.5, -81.4)]:
        assert m.contains(*m.project(lat, lon)), (lat, lon)


def test_the_distance_between_atlanta_and_seattle_is_to_scale():
    h = hubs()
    d = ((h["SEA"][0] - h["ATL"][0]) ** 2 + (h["SEA"][1] - h["ATL"][1]) ** 2) ** 0.5
    km_per_px = 3500 / d                      # about 3,500 km apart by air
    dallas_houston = ((h["DFW"][0] - h["IAH"][0]) ** 2 + (h["DFW"][1] - h["IAH"][1]) ** 2) ** 0.5
    assert 300 <= dallas_houston * km_per_px <= 420          # Dallas to Houston is about 360 km by air


def test_outline_path_is_one_closed_shape_with_every_point():
    d = m.outline_path()
    assert d.startswith("M") and d.endswith("Z") and d.count("L") == len(m.OUTLINE) - 1
    assert all(len(p.split(",")) == 2 for p in re.findall(r"[ML]?([\d.]+,[\d.]+)", d))


def test_outline_is_compact_and_a_simple_polygon_without_duplicate_points():
    assert 100 <= len(m.OUTLINE) <= 160 and len(set(m.OUTLINE)) == len(m.OUTLINE)
    assert len(m.outline_path()) < 3000
