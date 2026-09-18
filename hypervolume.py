"""
Monte Carlo hypervolume indicator, the standard performance metric for
comparing multi-objective search results (used here because an exact
hypervolume calculation over 4 objectives is expensive; Monte Carlo
estimation is the standard fallback in the multi-objective optimization
literature once dimensionality goes beyond 2-3 objectives).

All objectives here are already normalized to [0,1] with higher=better,
so the reference point is the origin (0,0,0,0), the worst possible
design, and the hypervolume of a solution set S is the volume of the
region dominated by at least one member of S: the fraction of the unit
hypercube [0,1]^k that lies within [0, p] for some p in S.

Verified in test_hypervolume.py against an exact closed-form 2D case
(a hand-computed union-of-rectangles area) before being trusted for the
real 4-objective study.
"""

import random


def _dominates_point(p, x):
    """True if point p (a design's objectives) dominates sample x in the
    hypervolume sense: x lies in the box from the origin to p."""
    return all(x[k] <= p[k] for k in p)


def monte_carlo_hypervolume(front_objectives, objective_keys, n_samples=200_000, seed=0):
    """front_objectives: list of objective dicts (a Pareto-optimal set,
    but works for any set, dominated points simply contribute nothing
    extra). Returns an estimate of the hypervolume dominated by this
    set, reference point at the origin, over the unit hypercube."""
    if not front_objectives:
        return 0.0
    rng = random.Random(seed)
    keys = objective_keys
    hits = 0
    points = [{k: p[k] for k in keys} for p in front_objectives]
    for _ in range(n_samples):
        x = {k: rng.random() for k in keys}
        for p in points:
            if _dominates_point(p, x):
                hits += 1
                break
    return hits / n_samples


def exact_hypervolume_2d(front_objectives, objective_keys):
    """Exact hypervolume for exactly 2 objectives, reference point at
    the origin: the union of axis-aligned boxes [0,x_i] x [0,y_i].

    Sweep points in ascending x order. The band of x-values between two
    consecutive x's is covered, at height y, by whichever point at or
    beyond that x has the largest y (its box is the tallest one still
    reaching that far right), i.e. the suffix-max of y over points
    sorted by ascending x. Summing (band width x suffix-max height)
    over all bands gives the exact union area. Used only to verify the
    Monte Carlo estimator above; not used for the real 4-objective
    study (see test_hypervolume.py)."""
    assert len(objective_keys) == 2
    k1, k2 = objective_keys
    pts = sorted(({k1: p[k1], k2: p[k2]} for p in front_objectives), key=lambda p: p[k1])
    n = len(pts)
    suffix_max_y = [0.0] * n
    running = 0.0
    for i in range(n - 1, -1, -1):
        running = max(running, pts[i][k2])
        suffix_max_y[i] = running

    hv = 0.0
    prev_x = 0.0
    for i in range(n):
        hv += (pts[i][k1] - prev_x) * suffix_max_y[i]
        prev_x = pts[i][k1]
    return hv
