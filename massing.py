"""
Massing generator: the "Generator" tool.

Produces a candidate massing, per-floor footprints trimmed by BOTH a
standard zoning setback envelope and a real view corridor's sloped
geodetic height ceiling, exactly the same two constraints and the same
verified half-plane-clip mechanics as vancouver-view-corridor-massing,
now parameterized by rotation angle, target floor count, and floor
height so a search/optimization process (deterministic sweep or
AI-directed) can propose and evaluate many candidates instead of one
fixed example.

Site, corridor placement, and the BASE_ELEV_M / SLOPE placeholder
convention are unchanged from that repository: search "PLACEHOLDER"
below.
"""

from geometry_core import (
    clip_halfplane, offset_polygon_inward, shoelace_area,
    polygon_centroid, rotate_polygon, derive_axis, lonlat_to_local_m,
)
from viewcone_data import fetch_view_cone

# PLACEHOLDER, as in vancouver-view-corridor-massing: the open dataset
# gives corridor geometry, not per-site elevation limits. Chosen only to
# produce a legible, correctly-behaved worked example.
BASE_ELEV_M = 40.0
SLOPE = 0.5

SITE_WIDTH_M = 40.0
SITE_DEPTH_M = 60.0
SITE_CENTER_DIST_FRACTION = 0.05

# A fixed, adjacent public-space sample point (e.g. a park/plaza edge
# to the south of the site), used as the solar-access evaluator's
# target. Fixed in world space (a real adjacent park doesn't move even
# as candidate rotations are explored), placed 60m south of the site
# center, safely outside the ~36m circumscribing radius of the 40x60m
# site footprint at every tested rotation, so the metric always reflects
# shadow actually reaching the park, not the target sitting under the
# building itself.
TARGET_OFFSET_M = (0.0, -60.0)  # relative to site center, in local (east, north) m


_CORRIDOR_CACHE = {}


def get_corridor_context():
    """Fetches (or reuses within a process) the real corridor apex/axis
    and the fixed candidate site polygon derived from it. Cached so a
    multi-round agent search doesn't refetch the API every iteration."""
    if _CORRIDOR_CACHE:
        return _CORRIDOR_CACHE
    cone = fetch_view_cone("J1")
    poly_local = [lonlat_to_local_m(lon, lat, *cone["polygon_lonlat"][0]) for lon, lat in cone["polygon_lonlat"]]
    apex, axis, axis_length = derive_axis(poly_local)
    site_center_dist = axis_length * SITE_CENTER_DIST_FRACTION
    center = (apex[0] + axis[0] * site_center_dist, apex[1] + axis[1] * site_center_dist)
    perp = (-axis[1], axis[0])
    hw, hd = SITE_WIDTH_M / 2, SITE_DEPTH_M / 2
    base_site_poly = [
        (center[0] - axis[0] * hd - perp[0] * hw, center[1] - axis[1] * hd - perp[1] * hw),
        (center[0] + axis[0] * hd - perp[0] * hw, center[1] + axis[1] * hd - perp[1] * hw),
        (center[0] + axis[0] * hd + perp[0] * hw, center[1] + axis[1] * hd + perp[1] * hw),
        (center[0] - axis[0] * hd + perp[0] * hw, center[1] - axis[1] * hd + perp[1] * hw),
    ]
    target_point = (center[0] + TARGET_OFFSET_M[0], center[1] + TARGET_OFFSET_M[1])
    _CORRIDOR_CACHE.update({
        "cone": cone, "apex": apex, "axis": axis, "axis_length": axis_length,
        "center": center, "base_site_poly": base_site_poly, "target_point": target_point,
    })
    return _CORRIDOR_CACHE


def generate_massing(rotation_deg=0.0, setback_m=3.0, floor_height_m=3.5,
                      candidate_max_floors=45):
    """Generates a candidate design: rotates the site footprint about its
    own centroid (fixed area, fixed centroid, per RQ2 of the earlier view
    corridor study), applies the zoning setback, then trims every floor
    against the real sloped view-corridor ceiling. Returns per-floor
    footprints plus summary stats used by every downstream evaluator."""
    ctx = get_corridor_context()
    apex, axis = ctx["apex"], ctx["axis"]

    site_poly = rotate_polygon(ctx["base_site_poly"], rotation_deg, center=ctx["center"])
    zoning_footprint = offset_polygon_inward(site_poly, setback_m)
    zoning_area = shoelace_area(zoning_footprint)

    floors = []
    for i in range(candidate_max_floors):
        z0 = BASE_ELEV_M + i * floor_height_m
        z1 = BASE_ELEV_M + (i + 1) * floor_height_m
        min_dist = (z1 - BASE_ELEV_M) / SLOPE
        ox = apex[0] + axis[0] * min_dist
        oy = apex[1] + axis[1] * min_dist
        clipped = clip_halfplane(zoning_footprint, ox, oy, axis[0], axis[1])
        area = shoelace_area(clipped) if len(clipped) >= 3 else 0.0
        if area <= 0.5:
            if floors:
                break
            else:
                continue
        floors.append({"index": i, "z0": z0, "z1": z1, "footprint": clipped, "area": area})

    gfa = sum(f["area"] for f in floors)
    height_achieved = (floors[-1]["z1"] - BASE_ELEV_M) if floors else 0.0
    ground_footprint = floors[0]["footprint"] if floors else zoning_footprint

    return {
        "rotation_deg": rotation_deg,
        "setback_m": setback_m,
        "floor_height_m": floor_height_m,
        "site_poly": site_poly,
        "zoning_footprint": zoning_footprint,
        "zoning_area_m2": round(zoning_area, 1),
        "floors": floors,
        "floor_count": len(floors),
        "gfa_m2": round(gfa, 1),
        "height_achieved_m": round(height_achieved, 1),
        "ground_footprint": ground_footprint,
        "target_point": ctx["target_point"],
        "view_corridor_binding": len(floors) < candidate_max_floors,
    }
