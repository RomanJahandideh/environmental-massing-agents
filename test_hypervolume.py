"""
Verifies the hypervolume module against hand-computed exact cases
before it is trusted anywhere else. Run with: python test_hypervolume.py
"""

from hypervolume import exact_hypervolume_2d, monte_carlo_hypervolume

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


# Single point: HV = x*y exactly.
p1 = [{"x": 0.6, "y": 0.8}]
check("exact_hypervolume_2d: single point == x*y", abs(exact_hypervolume_2d(p1, ["x", "y"]) - 0.48) < 1e-9)

# Two points, hand-computed union area (worked out in hypervolume.py's
# own docstring derivation): 0.9*0.3 + 0.3*0.9 - overlap(0.3*0.3) = 0.45
p2 = [{"x": 0.9, "y": 0.3}, {"x": 0.3, "y": 0.9}]
check("exact_hypervolume_2d: two-point union == 0.45", abs(exact_hypervolume_2d(p2, ["x", "y"]) - 0.45) < 1e-9)

# A dominated third point must not change the exact hypervolume.
p3 = p2 + [{"x": 0.1, "y": 0.1}]  # dominated by both existing points
check("exact_hypervolume_2d: a dominated point adds nothing",
      abs(exact_hypervolume_2d(p3, ["x", "y"]) - 0.45) < 1e-9)

# Monte Carlo must converge close to the exact value with enough samples.
mc = monte_carlo_hypervolume(p2, ["x", "y"], n_samples=300_000, seed=1)
check("monte_carlo_hypervolume converges to the exact 2D value (%.4f vs 0.45)" % mc, abs(mc - 0.45) < 0.01)

# Monotonicity: adding a genuinely better point can only increase HV;
# adding a dominated point cannot decrease it.
better = p2 + [{"x": 0.95, "y": 0.95}]
hv_before = exact_hypervolume_2d(p2, ["x", "y"])
hv_after = exact_hypervolume_2d(better, ["x", "y"])
check("adding a dominating point increases HV", hv_after > hv_before)

# Full coverage sanity check: a single point at (1,1) should dominate
# the entire unit square, HV == 1.0 exactly.
full = [{"x": 1.0, "y": 1.0}]
check("point at (1,1) covers the full unit square", abs(exact_hypervolume_2d(full, ["x", "y"]) - 1.0) < 1e-9)

print("\n%d passed, %d failed" % (PASS, FAIL))
if FAIL:
    raise SystemExit(1)
