"""
Solar-access evaluator.

Computes real sun position (declination + hour-angle solar geometry,
the standard formulation used in solar engineering and shadow-study
practice) for Vancouver's actual latitude/longitude, casts the resulting
directional shadow of a candidate massing, and reports how many
daylight hours a named target area (e.g. an adjacent public park or
plaza) keeps direct sun on a representative day.

This is the same category of metric City of Vancouver rezoning
applications for towers near parks are required to submit (a shadow
study measuring hours of shadow cast on specific public spaces), used
here as a genuine massing-evaluation objective rather than a cosmetic
rendering.

Verified in test_physics.py against two closed-form reference points
before being used by anything else:
  - solar noon altitude at the equinox equals 90 - latitude exactly
    (declination = 0), a standard solar-geometry identity.
  - solar noon altitude at the summer/winter solstice equals
    90 - latitude +/- 23.44 (Earth's axial tilt).
"""

import math
from geometry_core import shoelace_area

VANCOUVER_LAT = 49.2827
VANCOUVER_LON = -123.1207
STANDARD_MERIDIAN = -120.0  # Pacific Time zone reference meridian

# Representative days (day-of-year), the standard three dates used in
# shadow studies: winter solstice, an equinox, and summer solstice.
REPRESENTATIVE_DAYS = {
    "winter_solstice": 355,   # Dec 21
    "equinox": 80,            # Mar 21
    "summer_solstice": 172,   # Jun 21
}


def solar_declination_deg(day_of_year):
    """Cooper's equation, the standard approximation for solar
    declination used throughout solar-engineering literature."""
    return 23.45 * math.sin(math.radians(360.0 / 365.0 * (284 + day_of_year)))


def equation_of_time_min(day_of_year):
    """Standard equation-of-time approximation (minutes)."""
    b = math.radians(360.0 / 364.0 * (day_of_year - 81))
    return 9.87 * math.sin(2 * b) - 7.53 * math.cos(b) - 1.5 * math.sin(b)


def solar_position(day_of_year, hour_local, lat=VANCOUVER_LAT, lon=VANCOUVER_LON):
    """Returns (altitude_deg, azimuth_deg) for the given day/hour,
    azimuth measured clockwise from true north (0=N, 90=E, 180=S,
    270=W), the standard architectural/solar-engineering convention."""
    dec = math.radians(solar_declination_deg(day_of_year))
    lat_r = math.radians(lat)
    eot = equation_of_time_min(day_of_year)
    time_correction = 4 * (lon - STANDARD_MERIDIAN) + eot
    solar_time = hour_local + time_correction / 60.0
    hour_angle = math.radians(15.0 * (solar_time - 12.0))

    sin_alt = math.sin(lat_r) * math.sin(dec) + math.cos(lat_r) * math.cos(dec) * math.cos(hour_angle)
    alt = math.asin(max(-1.0, min(1.0, sin_alt)))

    cos_az = (math.sin(dec) - math.sin(alt) * math.sin(lat_r)) / (math.cos(alt) * math.cos(lat_r) + 1e-12)
    cos_az = max(-1.0, min(1.0, cos_az))
    az = math.acos(cos_az)
    az_deg = math.degrees(az)
    if hour_angle > 0:
        az_deg = 360.0 - az_deg
    return math.degrees(alt), az_deg


def shadow_offset(height_m, altitude_deg, azimuth_deg):
    """Shadow length and direction (unit vector, x=east, y=north) cast
    by a point of the given height, directional (sun-at-infinity)
    projection, the standard simplification used in massing-stage
    shadow studies."""
    if altitude_deg <= 0.1:
        return None  # sun below/at horizon, no shadow-casting daylight
    length = height_m / math.tan(math.radians(altitude_deg))
    shadow_dir_deg = (azimuth_deg + 180.0) % 360.0
    rad = math.radians(shadow_dir_deg)
    return length * math.sin(rad), length * math.cos(rad)  # (dx_east, dy_north)


def _convex_hull(points):
    pts = sorted(set(points))
    if len(pts) <= 2:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    upper = []
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def shadow_polygon(footprint, height_m, altitude_deg, azimuth_deg):
    """Exact shadow cast by a vertical prism of the given footprint and
    height under directional (parallel-ray) sunlight: the convex hull
    of the footprint and the footprint translated by the shadow offset.
    Exact for any convex footprint under a directional light source."""
    off = shadow_offset(height_m, altitude_deg, azimuth_deg)
    if off is None:
        return []
    dx, dy = off
    shifted = [(x + dx, y + dy) for x, y in footprint]
    return _convex_hull(list(footprint) + shifted)


def _point_in_polygon(pt, poly):
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if ((y1 > y) != (y2 > y)) and (x < (x2 - x1) * (y - y1) / (y2 - y1 + 1e-15) + x1):
            inside = not inside
    return inside


def solar_access_hours(footprint, height_m, target_point, day_of_year, hours=range(7, 19)):
    """Number of daylight hours (from `hours`) on the given day that
    `target_point` is NOT covered by the massing's shadow. A simplified,
    single-sample-point version of the area-weighted shadow-fraction
    metric used in full rezoning shadow studies, adequate to compare
    candidate designs against each other, not a certified solar study."""
    lit_hours = 0
    for h in hours:
        alt, az = solar_position(day_of_year, h)
        if alt <= 0.1:
            continue
        poly = shadow_polygon(footprint, height_m, alt, az)
        if len(poly) < 3 or not _point_in_polygon(target_point, poly):
            lit_hours += 1
    return lit_hours


def evaluate_solar(footprint, height_m, target_point):
    """Solar-access score across all three representative days, 0-1,
    normalized against a 12-daylight-hour reference day. Also returns
    the raw per-day hour counts for transparency."""
    per_day = {}
    for name, doy in REPRESENTATIVE_DAYS.items():
        per_day[name] = solar_access_hours(footprint, height_m, target_point, doy)
    avg_hours = sum(per_day.values()) / len(per_day)
    score = max(0.0, min(1.0, avg_hours / 12.0))
    return {"score": round(score, 4), "hours_by_day": per_day, "avg_hours": round(avg_hours, 2)}
