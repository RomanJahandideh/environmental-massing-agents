"""
Standalone verification of every deterministic evaluator, run BEFORE
any of them are wired into the MCP server or the agent orchestrator.
Same discipline as test_geometry.py in vancouver-view-corridor-massing:
hand-computed or closed-form expected values, checked directly.

Run with: python test_physics.py
"""

import math
from geometry_core import rotate_polygon, polygon_centroid, shoelace_area
from solar import solar_position, shadow_polygon, evaluate_solar, VANCOUVER_LAT
from carbon import evaluate_carbon, compare_materials
from wind import evaluate_wind
from pareto import pareto_front, dominates

PASS = 0
FAIL = 0


def check(name, cond):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS:", name)
    else:
        FAIL += 1
        print("FAIL:", name)


# ---------------------------------------------------------------------
# geometry_core: rotation must preserve area and centroid
# ---------------------------------------------------------------------
square = [(0, 0), (10, 0), (10, 10), (0, 10)]
rotated = rotate_polygon(square, 37.0)
check("rotate_polygon preserves area", abs(shoelace_area(rotated) - 100.0) < 1e-6)
c0 = polygon_centroid(square)
c1 = polygon_centroid(rotated)
check("rotate_polygon preserves centroid", math.hypot(c0[0] - c1[0], c0[1] - c1[1]) < 1e-6)
check("rotate_polygon(0deg) is identity", all(
    math.hypot(a[0] - b[0], a[1] - b[1]) < 1e-9 for a, b in zip(square, rotate_polygon(square, 0.0))
))

# ---------------------------------------------------------------------
# solar: closed-form solar-noon altitude identities
# ---------------------------------------------------------------------
# Equinox (day 80): declination ~0, solar noon altitude should be
# ~ 90 - latitude, a standard solar-geometry identity.
alt_eq, _ = solar_position(80, 12.0)
expected_eq = 90.0 - VANCOUVER_LAT
check("equinox solar-noon altitude ~ 90-lat (%.2f vs %.2f)" % (alt_eq, expected_eq),
      abs(alt_eq - expected_eq) < 1.5)

# Summer solstice (day 172): altitude ~ 90 - lat + 23.44 (axial tilt)
alt_ss, _ = solar_position(172, 12.0)
expected_ss = 90.0 - VANCOUVER_LAT + 23.44
check("summer solstice solar-noon altitude ~ 90-lat+23.44 (%.2f vs %.2f)" % (alt_ss, expected_ss),
      abs(alt_ss - expected_ss) < 1.5)

# Winter solstice (day 355): altitude ~ 90 - lat - 23.44
alt_ws, _ = solar_position(355, 12.0)
expected_ws = 90.0 - VANCOUVER_LAT - 23.44
check("winter solstice solar-noon altitude ~ 90-lat-23.44 (%.2f vs %.2f)" % (alt_ws, expected_ws),
      abs(alt_ws - expected_ws) < 1.5)

check("summer solstice sun is higher than winter solstice", alt_ss > alt_ws)

# Shadow polygon: a 10x10 footprint at height 20m with sun at 45deg
# altitude should cast a shadow whose extent beyond the footprint is
# exactly height / tan(45deg) = 20m, a direct trig identity.
footprint = [(0, 0), (10, 0), (10, 10), (0, 10)]
poly = shadow_polygon(footprint, 20.0, altitude_deg=45.0, azimuth_deg=180.0)  # sun due south -> shadow due north
max_y = max(p[1] for p in poly)
check("shadow length at 45deg altitude == height (20m)", abs(max_y - 10.0 - 20.0) < 0.5)

# No shadow when sun is below horizon
check("no shadow below horizon", shadow_polygon(footprint, 20.0, 0.0, 180.0) == [])

# ---------------------------------------------------------------------
# carbon: mass timber must score better (higher) than concrete, and the
# total must equal GFA x intensity exactly (it's a direct multiplication,
# not an approximation)
# ---------------------------------------------------------------------
gfa = 10000.0
mt = evaluate_carbon(gfa, "mass_timber")
co = evaluate_carbon(gfa, "concrete")
check("mass timber total = GFA x intensity exactly",
      abs(mt["total_kgco2e"] - gfa * 350.0) < 1e-6)
check("mass timber scores better than concrete", mt["score"] > co["score"])
cmp_ = compare_materials(gfa)
check("compare_materials: concrete is 0% vs itself", cmp_["concrete"]["pct_vs_concrete"] == 0.0)
check("compare_materials: mass timber is negative % vs concrete (lower carbon)",
      cmp_["mass_timber"]["pct_vs_concrete"] < 0)

# ---------------------------------------------------------------------
# wind: a very tall, narrow footprint must score worse than a squat one
# of the same footprint area
# ---------------------------------------------------------------------
squat = [(0, 0), (20, 0), (20, 20), (0, 20)]   # 400 m^2 footprint
w_squat = evaluate_wind(squat, height_m=20.0)   # slenderness = 1.0
w_tower = evaluate_wind(squat, height_m=160.0)  # slenderness = 8.0
check("taller massing has higher slenderness", w_tower["slenderness_ratio"] > w_squat["slenderness_ratio"])
check("taller massing scores worse on wind", w_tower["score"] < w_squat["score"])
check("slenderness ratio matches height/sqrt(area) exactly",
      abs(w_tower["slenderness_ratio"] - 160.0 / math.sqrt(400.0)) < 1e-6)
check("downwash flagged above threshold", w_tower["downwash_risk_flagged"] is True)
check("downwash not flagged for squat massing", w_squat["downwash_risk_flagged"] is False)

# ---------------------------------------------------------------------
# pareto: hand-built 4-point example with a known-correct Pareto set
# ---------------------------------------------------------------------
# A dominates D (better or equal on both, strictly better on one).
# B and C trade off against each other and against A -> all three of
# A, B, C should be Pareto-optimal; D should be excluded.
pts = [
    {"id": "A", "x": 0.9, "y": 0.5},
    {"id": "B", "x": 0.5, "y": 0.9},
    {"id": "C", "x": 0.7, "y": 0.7},
    {"id": "D", "x": 0.6, "y": 0.4},  # dominated by A (0.9>=0.6, 0.5>=0.4, strictly better on x)
]
front = pareto_front(pts, ["x", "y"])
front_ids = sorted(p["id"] for p in front)
check("pareto_front excludes the dominated point D", "D" not in front_ids)
check("pareto_front keeps A, B, C", front_ids == ["A", "B", "C"])
check("dominates() is correct on the hand-built A/D pair", dominates(pts[0], pts[3], ["x", "y"]))
check("dominates() is false for equal points", dominates(pts[0], pts[0], ["x", "y"]) is False)

print("\n%d passed, %d failed" % (PASS, FAIL))
if FAIL:
    raise SystemExit(1)
