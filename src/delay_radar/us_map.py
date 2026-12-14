"""A simplified outline of the lower 48 states and the math to place airports on it.

The outline is a hand-simplified coastline and border (about 130 points, longitude and latitude),
good for a small decorative map, not for navigation. It is projected with an Albers equal-area
conic projection, the usual choice for maps of the United States, then fitted to the drawing box."""
import math

WIDTH, HEIGHT, PAD = 600, 380, 14

# (longitude, latitude), clockwise from the north-west corner.
OUTLINE = [
    (-124.7, 48.4), (-123.2, 48.2), (-122.8, 49.0), (-95.2, 49.0), (-94.6, 48.7), (-93.0, 48.6),
    (-91.4, 48.1), (-89.6, 48.0), (-92.0, 46.8), (-90.4, 46.6), (-88.4, 47.4), (-87.0, 46.5),
    (-84.9, 46.9), (-83.5, 46.0), (-84.7, 45.8), (-83.4, 45.2), (-83.9, 43.7), (-82.4, 43.0),
    (-83.1, 42.2), (-82.7, 41.6), (-81.0, 41.9), (-79.0, 42.8), (-79.0, 43.3), (-76.5, 43.6),
    (-76.3, 44.2), (-75.0, 44.9), (-74.7, 45.0), (-71.5, 45.0), (-71.0, 45.3), (-70.3, 46.3),
    (-70.0, 46.7), (-69.2, 47.45), (-68.3, 47.35), (-67.8, 47.1), (-67.8, 45.7), (-67.0, 44.8),
    (-68.2, 44.3), (-69.0, 44.0), (-70.2, 43.6), (-70.7, 43.1), (-70.6, 42.6), (-71.0, 42.3),
    (-70.6, 41.9), (-70.0, 42.0), (-69.95, 41.7), (-70.6, 41.55), (-71.4, 41.4), (-72.9, 41.25),
    (-73.7, 40.9), (-74.0, 40.6), (-74.0, 40.0), (-74.9, 38.9), (-75.2, 38.0), (-75.5, 37.2),
    (-76.0, 36.9), (-75.5, 35.3), (-76.5, 34.7), (-77.9, 33.9), (-79.0, 33.3), (-80.0, 32.6),
    (-81.1, 32.0), (-81.4, 30.7), (-81.3, 29.8), (-80.6, 28.4), (-80.0, 26.8), (-80.1, 25.8),
    (-80.4, 25.2), (-81.1, 25.1), (-81.8, 26.1), (-82.6, 27.7), (-82.8, 28.9), (-83.7, 29.9),
    (-84.3, 30.0), (-85.3, 29.7), (-86.5, 30.4), (-88.0, 30.3), (-89.3, 30.3), (-89.2, 29.0),
    (-90.2, 29.1), (-91.3, 29.3), (-92.3, 29.5), (-93.8, 29.7), (-94.7, 29.3), (-95.9, 28.6),
    (-97.2, 27.7), (-97.4, 26.8), (-97.15, 25.95), (-99.1, 26.4), (-99.5, 27.5), (-100.3, 28.3),
    (-100.9, 29.3), (-101.4, 29.8), (-102.4, 29.8), (-102.8, 29.2), (-103.2, 29.0), (-104.5, 29.6),
    (-104.9, 30.6), (-106.5, 31.8), (-108.2, 31.8), (-108.2, 31.3), (-111.1, 31.3), (-114.8, 32.5),
    (-117.1, 32.5), (-117.3, 33.1), (-118.4, 33.7), (-118.5, 34.0), (-119.2, 34.1), (-120.5, 34.5),
    (-120.7, 35.2), (-121.9, 36.6), (-122.5, 37.5), (-123.0, 38.0), (-123.7, 38.9), (-124.3, 40.4),
    (-124.1, 41.9), (-124.5, 42.8), (-124.1, 44.0), (-124.0, 46.2), (-124.1, 47.0),
]


def _albers(lat: float, lon: float, lat1=29.5, lat2=45.5, lat0=37.5, lon0=-96.0) -> tuple[float, float]:
    """Albers equal-area conic on the unit sphere."""
    r = math.radians
    n = (math.sin(r(lat1)) + math.sin(r(lat2))) / 2
    c = math.cos(r(lat1)) ** 2 + 2 * n * math.sin(r(lat1))
    rho = math.sqrt(c - 2 * n * math.sin(r(lat))) / n
    rho0 = math.sqrt(c - 2 * n * math.sin(r(lat0))) / n
    theta = n * r(lon - lon0)
    return rho * math.sin(theta), rho0 - rho * math.cos(theta)


def _fit():
    pts = [_albers(lat, lon) for lon, lat in OUTLINE]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    scale = min((WIDTH - 2 * PAD) / (x1 - x0), (HEIGHT - 2 * PAD) / (y1 - y0))
    ox = (WIDTH - scale * (x1 - x0)) / 2 - scale * x0
    oy = (HEIGHT - scale * (y1 - y0)) / 2 + scale * y1
    return scale, ox, oy


_SCALE, _OX, _OY = _fit()


def project(lat: float, lon: float) -> tuple[float, float]:
    """Latitude and longitude in degrees -> x, y in the drawing box (y grows downward)."""
    x, y = _albers(lat, lon)
    return round(_OX + _SCALE * x, 1), round(_OY - _SCALE * y, 1)


def outline_path() -> str:
    """The SVG path data for the outline, closed."""
    pts = [project(lat, lon) for lon, lat in OUTLINE]
    return "M" + " L".join(f"{x},{y}" for x, y in pts) + " Z"


def contains(x: float, y: float) -> bool:
    """Is a projected point inside the outline? (ray casting)"""
    pts = [project(lat, lon) for lon, lat in OUTLINE]
    inside = False
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside
