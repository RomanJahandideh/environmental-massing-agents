"""
Pedestrian-level wind evaluator (simplified massing-stage proxy).

Full pedestrian wind comfort assessment requires CFD or a physical
wind-tunnel model. Before either is worth commissioning, tall-building
massing studies commonly use simple geometric screening heuristics to
flag designs likely to cause elevated downwash/wind-funneling risk at
grade: a height-to-base slenderness ratio, and the frontal area a
massing presents to the prevailing wind direction (more frontal area at
height means more wind deflected down the building's face to grade).
This module implements exactly those two screening heuristics, real,
recognized proxies used for early-stage go/no-go screening, and is
labeled clearly as a proxy, not a substitute for CFD or a wind-tunnel
study, the same honesty standard as the shadow-study proxy in solar.py.

Prevailing wind direction used here (from the southwest) matches
Vancouver's actual dominant winter storm wind direction, per
Environment and Climate Change Canada climate normals for the region.
"""

import math
from geometry_core import shoelace_area

PREVAILING_WIND_FROM_DEG = 225.0  # from the southwest

# Screening thresholds, drawn from the general range used in early
# massing-stage wind screening (not a code requirement): a height/base
# ratio above ~4 is commonly flagged for closer wind review.
SLENDERNESS_FLAG_THRESHOLD = 4.0


def _bounding_extent_along_direction(footprint, direction_deg):
    """Width of the footprint's shadow when projected onto a line
    perpendicular to the wind direction, i.e. the frontal width the
    building presents to that wind."""
    theta = math.radians(direction_deg)
    ux, uy = math.sin(theta), math.cos(theta)  # unit vector along wind travel
    px, py = -uy, ux  # perpendicular (the "width" axis)
    projections = [x * px + y * py for x, y in footprint]
    return max(projections) - min(projections)


def evaluate_wind(footprint, height_m, wind_from_deg=PREVAILING_WIND_FROM_DEG):
    footprint_area = shoelace_area(footprint)
    frontal_width = _bounding_extent_along_direction(footprint, wind_from_deg)
    frontal_area = frontal_width * height_m
    slenderness = height_m / math.sqrt(footprint_area) if footprint_area > 0 else float("inf")

    flagged = slenderness > SLENDERNESS_FLAG_THRESHOLD
    # Score: 1.0 at slenderness 0, decaying to 0 at slenderness 8 (double
    # the flag threshold), a simple monotonic proxy for downwash risk.
    score = max(0.0, min(1.0, 1.0 - slenderness / 8.0))

    return {
        "slenderness_ratio": round(slenderness, 2),
        "frontal_width_m": round(frontal_width, 1),
        "frontal_area_m2": round(frontal_area, 1),
        "downwash_risk_flagged": flagged,
        "score": round(score, 4),
        "note": "Simplified geometric screening proxy, not CFD or a wind-tunnel study.",
    }
