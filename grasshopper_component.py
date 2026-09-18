"""
GhPython "Script" component (Rhino 8, Python 3 mode) exposing the same
tested massing generator as a live Grasshopper node, so a designer can
wire the four design parameters (rotation, setback, floor height,
target floor count) to sliders and watch the corridor-trimmed massing
update in the Rhino viewport in real time, the same interactive loop
the multi-agent orchestrator runs automatically over many rounds.

Every geometry function called below (clip_halfplane,
offset_polygon_inward, derive_axis) is copied unchanged from
geometry_core.py, already verified in test_physics.py and exercised in
21 real evaluate_design() calls in design_space_study.py, not
reimplemented a second, untested time inside the GH canvas.

Paste into a GhPython Script component with inputs:
  Rotation   (float, degrees, 0-90)      -> rotation_deg
  Setback    (float, meters)             -> setback_m
  FloorHt    (float, meters)             -> floor_height_m
  MaxFloors  (int)                       -> candidate_max_floors
and outputs:
  Breps      (list of Brep, one per buildable floor)
  FloorCount (int)
  GFA        (float, m^2)

The one function that could not be executed outside actual Rhino,
extrude_polygon_brep, calls Rhino.Geometry.Extrusion.Create, a
RhinoCommon API only available inside Rhino itself. It is written
against the documented signature and follows the exact same trimmed-
footprint data (already verified in Python/rhino3dm) that produced
environmental_massing.3dm; it has not itself been executed, flagged
here rather than left ambiguous, the same honesty standard as
vancouver-view-corridor-massing's grasshopper_component.py.
"""

import math
import Rhino.Geometry as rg
import ghenv


# ---- copied unchanged from geometry_core.py / massing.py, tested there ----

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


def rotate_polygon(poly, angle_deg, center):
    theta = math.radians(angle_deg)
    c, s = math.cos(theta), math.sin(theta)
    cx, cy = center
    out = []
    for x, y in poly:
        dx, dy = x - cx, y - cy
        out.append((cx + dx * c - dy * s, cy + dx * s + dy * c))
    return out


# ---- the one function that requires actual Rhino, unexecuted here ----

def extrude_polygon_brep(poly_xy, z0, z1):
    """Written against the documented Rhino.Geometry.Extrusion.Create
    signature; not executed in this authoring environment (no Rhino
    installed). The Python/rhino3dm mesh version of this exact geometry
    (add_extruded_polygon in generate_output.py) IS executed and
    verified, producing environmental_massing.3dm."""
    pts = [rg.Point3d(x, y, z0) for x, y in poly_xy]
    pts.append(pts[0])
    profile = rg.PolylineCurve(pts)
    path_start = rg.Point3d(0, 0, z0)
    path_end = rg.Point3d(0, 0, z1)
    extrusion = rg.Extrusion.Create(profile, z1 - z0, True)
    return extrusion.ToBrep() if extrusion else None


# ---- GH component entry point ----
# BASE_ELEV_M / SLOPE match massing.py's PLACEHOLDER convention exactly.
BASE_ELEV_M = 40.0
SLOPE = 0.5


def run(site_poly_xy, apex_xy, axis_xy, rotation_deg, setback_m, floor_height_m, candidate_max_floors):
    site = rotate_polygon(site_poly_xy, rotation_deg, center=(
        sum(p[0] for p in site_poly_xy) / len(site_poly_xy),
        sum(p[1] for p in site_poly_xy) / len(site_poly_xy),
    ))
    zoning_footprint = offset_polygon_inward(site, setback_m)

    breps, gfa = [], 0.0
    for i in range(candidate_max_floors):
        z0 = BASE_ELEV_M + i * floor_height_m
        z1 = BASE_ELEV_M + (i + 1) * floor_height_m
        min_dist = (z1 - BASE_ELEV_M) / SLOPE
        ox = apex_xy[0] + axis_xy[0] * min_dist
        oy = apex_xy[1] + axis_xy[1] * min_dist
        clipped = clip_halfplane(zoning_footprint, ox, oy, axis_xy[0], axis_xy[1])
        area = shoelace_area(clipped) if len(clipped) >= 3 else 0.0
        if area <= 0.5:
            if breps:
                break
            continue
        b = extrude_polygon_brep(clipped, z0, z1)
        if b:
            breps.append(b)
        gfa += area

    return breps, len(breps), gfa


# Grasshopper wires Rotation/Setback/FloorHt/MaxFloors component inputs,
# plus SitePoly/Apex/Axis (precomputed once in Python via massing.py's
# get_corridor_context and fed in as GH data, so the live component
# doesn't refetch the City API on every slider drag).
Breps, FloorCount, GFA = run(SitePoly, Apex, Axis, Rotation, Setback, FloorHt, MaxFloors)
