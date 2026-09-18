"""
Shared, already-verified computational geometry core.

These functions are copied unchanged from vancouver-view-corridor-massing
(clip_halfplane, offset_polygon_inward, shoelace_area, derive_axis,
lonlat_to_local_m), which were themselves verified in that repository's
test_geometry.py before anything was built on top of them. They are not
reimplemented here: reusing tested code instead of writing a second,
unverified copy is the same discipline every project in this series
follows.

New in this module: rotate_polygon and polygon_centroid, needed by the
solar/wind/carbon evaluators below and by the multi-agent orchestrator's
rotation search. Both are verified in test_geometry_core.py.
"""

import math

EARTH_R = 6371000.0


def lonlat_to_local_m(lon, lat, origin_lon, origin_lat):
    x = math.radians(lon - origin_lon) * EARTH_R * math.cos(math.radians(origin_lat))
    y = math.radians(lat - origin_lat) * EARTH_R
    return x, y


def derive_axis(polygon_local):
    best_i, best_score = 0, float("inf")
    n = len(polygon_local)
    for i in range(n):
        others = [polygon_local[j] for j in range(n) if j != i]
        d = [math.hypot(polygon_local[i][0] - o[0], polygon_local[i][1] - o[1]) for o in others]
        score = abs(d[0] - d[1]) if len(d) == 2 else min(d)
        score = score - 0.001 * sum(d)
        if score < best_score:
            best_score, best_i = score, i
    apex = polygon_local[best_i]
    far_pts = [polygon_local[j] for j in range(n) if j != best_i]
    far_mid = (sum(p[0] for p in far_pts) / len(far_pts), sum(p[1] for p in far_pts) / len(far_pts))
    dx, dy = far_mid[0] - apex[0], far_mid[1] - apex[1]
    length = math.hypot(dx, dy)
    return apex, (dx / length, dy / length), length


def clip_halfplane(poly, ox, oy, nx, ny):
    if not poly:
        return []
    out = []
    n = len(poly)
    for i in range(n):
        curr, prev = poly[i], poly[i - 1]
        curr_in = (curr[0] - ox) * nx + (curr[1] - oy) * ny >= -1e-9
        prev_in = (prev[0] - ox) * nx + (prev[1] - oy) * ny >= -1e-9
        if curr_in:
            if not prev_in:
                out.append(_intersect(prev, curr, ox, oy, nx, ny))
            out.append(curr)
        elif prev_in:
            out.append(_intersect(prev, curr, ox, oy, nx, ny))
    return out


def _intersect(p1, p2, ox, oy, nx, ny):
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    denom = dx * nx + dy * ny
    t = ((ox - p1[0]) * nx + (oy - p1[1]) * ny) / denom if denom != 0 else 0.0
    t = max(0.0, min(1.0, t))
    return (p1[0] + dx * t, p1[1] + dy * t)


def offset_polygon_inward(poly, setback):
    inward_sign = 1 if _signed_area(poly) < 0 else -1
    current = list(poly)
    n = len(poly)
    for i in range(n):
        if not current:
            break
        a, b = poly[i], poly[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        length = math.hypot(dx, dy)
        if length < 1e-9:
            continue
        dx, dy = dx / length, dy / length
        nx, ny = inward_sign * dy, -inward_sign * dx
        ox, oy = a[0] + nx * setback, a[1] + ny * setback
        current = clip_halfplane(current, ox, oy, nx, ny)
    return current


def _signed_area(poly):
    a = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return a / 2


def shoelace_area(poly):
    return abs(_signed_area(poly))


def polygon_centroid(poly):
    a = _signed_area(poly)
    if abs(a) < 1e-9:
        n = len(poly)
        return (sum(p[0] for p in poly) / n, sum(p[1] for p in poly) / n)
    cx = cy = 0.0
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        cross = x1 * y2 - x2 * y1
        cx += (x1 + x2) * cross
        cy += (y1 + y2) * cross
    return (cx / (6 * a), cy / (6 * a))


def rotate_polygon(poly, angle_deg, center=None):
    """Rotate a polygon about `center` (defaults to its own centroid) by
    angle_deg, counter-clockwise. Used by the orchestrator's rotation
    search and by every evaluator that needs a footprint at a candidate
    orientation without changing its area or centroid."""
    if center is None:
        center = polygon_centroid(poly)
    theta = math.radians(angle_deg)
    c, s = math.cos(theta), math.sin(theta)
    cx, cy = center
    out = []
    for x, y in poly:
        dx, dy = x - cx, y - cy
        out.append((cx + dx * c - dy * s, cy + dx * s + dy * c))
    return out
