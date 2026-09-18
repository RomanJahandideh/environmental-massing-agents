"""
RQ3 / H3: derives a closed-form prediction for how many corridor-
compliant floors a design achieves as a function of orientation, from
convex geometry alone, then checks it against the real simulated
massing rather than just observing that a relationship exists.

Derivation
----------
`massing.py` rotates the site rectangle about its own centroid, then
applies an exact inward offset by `setback_m` (offsetting a rectangle
by a uniform distance along every edge produces a smaller rectangle
with the same center, shrunk by `setback_m` on every side, an exact
identity, not an approximation). So after rotation and offsetting, the
buildable footprint is a rectangle with half-extents

    hd_eff = SITE_DEPTH_M/2 - setback_m
    hw_eff = SITE_WIDTH_M/2 - setback_m

rotated by `rotation_deg` from the corridor axis (the site's depth axis
is aligned with the corridor axis at rotation=0, by construction in
massing.py's get_corridor_context).

The corridor's sloped ceiling depends only on distance from the apex
along the axis. The farthest a rotated rectangle's corner reaches along
that axis, beyond its own center, is exactly the rectangle's SUPPORT
FUNCTION at angle theta, a standard identity in convex geometry:

    S(theta) = hd_eff * |cos(theta)| + hw_eff * |sin(theta)|

The site center sits at a fixed distance `center_dist` from the apex
along the axis (unaffected by rotation, since rotation is about the
center). The farthest surviving point is therefore at absolute distance
(center_dist + S(theta)) from the apex, which the sloped ceiling allows
up to elevation

    z_max(theta) = BASE_ELEV_M + SLOPE * (center_dist + S(theta))

giving a predicted floor count of floor[(z_max(theta) - BASE_ELEV_M) /
floor_height_m] = floor[SLOPE * (center_dist + S(theta)) / floor_height_m].

This predicts floor count from pure geometry, with no simulation
involved, before a single floor is actually clipped. test below checks
it against the real, independently-computed simulation.

Run with: python orientation_yield_theory.py
"""

import math

from massing import get_corridor_context, generate_massing, SITE_WIDTH_M, SITE_DEPTH_M, BASE_ELEV_M, SLOPE


def predicted_floor_count(rotation_deg, setback_m, floor_height_m):
    ctx = get_corridor_context()
    apex, axis, center = ctx["apex"], ctx["axis"], ctx["center"]
    center_dist = (center[0] - apex[0]) * axis[0] + (center[1] - apex[1]) * axis[1]

    hd_eff = SITE_DEPTH_M / 2 - setback_m
    hw_eff = SITE_WIDTH_M / 2 - setback_m
    theta = math.radians(rotation_deg)
    support = hd_eff * abs(math.cos(theta)) + hw_eff * abs(math.sin(theta))

    z_max = BASE_ELEV_M + SLOPE * (center_dist + support)
    return math.floor((z_max - BASE_ELEV_M) / floor_height_m), support, center_dist


def run(rotations=range(0, 91, 5), setback_m=3.0, floor_height_m=3.5):
    print("theta | predicted floors | actual floors | error")
    errors = []
    rows = []
    for rot in rotations:
        pred, support, center_dist = predicted_floor_count(rot, setback_m, floor_height_m)
        actual = generate_massing(rotation_deg=rot, setback_m=setback_m,
                                   floor_height_m=floor_height_m)["floor_count"]
        err = actual - pred
        errors.append(err)
        rows.append((rot, pred, actual, err))
        print("%5d | %16d | %13d | %+d" % (rot, pred, actual, err))

    max_abs_err = max(abs(e) for e in errors)
    mean_abs_err = sum(abs(e) for e in errors) / len(errors)
    print("\nmax |error| = %d floor(s), mean |error| = %.2f floor(s), across %d orientations"
          % (max_abs_err, mean_abs_err, len(errors)))
    print("H3 %s: predicted floor count matches simulation within 1 floor at every tested orientation."
          % ("CONFIRMED" if max_abs_err <= 1 else "NOT CONFIRMED"))
    return rows


if __name__ == "__main__":
    import json
    rows = run()
    with open("orientation_yield_theory_result.json", "w") as f:
        json.dump([{"rotation_deg": r, "predicted_floors": p, "actual_floors": a, "error": e} for r, p, a, e in rows], f, indent=2)
    print("\nWrote orientation_yield_theory_result.json")
