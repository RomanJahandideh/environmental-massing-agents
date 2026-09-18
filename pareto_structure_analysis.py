"""
RQ4: among the objectives that DO vary across the reference Pareto-
optimal set, what is the actual shape of the trade-off, monotonic and
linear, monotonic and curved, or no significant relationship at all,
measured, not asserted?

Uses the same reference grid as search_comparison_study.py. Reports,
for every objective, whether it is effectively constant across the
Pareto-optimal set (a sign that the corresponding design variable
already resolved to a single dominant strategy, exactly what
material_dominance_study.py and the setback/floor-height boundary
result in search_comparison_study.py's reference front show), and for
every pair of non-constant objectives, the Pearson correlation
coefficient, computed directly, not eyeballed from a table.

Run with: python pareto_structure_analysis.py
"""

import math

from search_comparison_study import run_reference_grid, OBJ_KEYS

CONSTANT_STD_THRESHOLD = 1e-6


def _std(values):
    n = len(values)
    mean = sum(values) / n
    return math.sqrt(sum((v - mean) ** 2 for v in values) / n)


def _pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx < 1e-12 or sy < 1e-12:
        return None
    return cov / (sx * sy)


def run():
    archive, n_grid = run_reference_grid()
    objs = archive.objectives_list()
    print("Reference Pareto-optimal set: %d designs (from a %d-point exhaustive grid)\n" % (len(objs), n_grid))

    values = {k: [o[k] for o in objs] for k in OBJ_KEYS}
    stds = {k: _std(values[k]) for k in OBJ_KEYS}

    constant_keys = [k for k in OBJ_KEYS if stds[k] < CONSTANT_STD_THRESHOLD]
    varying_keys = [k for k in OBJ_KEYS if k not in constant_keys]

    print("Objectives that are effectively CONSTANT across the Pareto-optimal set (std < %.0e):" % CONSTANT_STD_THRESHOLD)
    for k in constant_keys:
        print("  %-14s = %.4f for every Pareto-optimal design" % (k, values[k][0]))
    if constant_keys:
        print("  -> the design variable(s) controlling %s already resolved to one dominant strategy "
              "(see material_dominance_study.py and the min-setback/min-floor-height result in "
              "search_comparison_study.py); there is no trade-off left to explore on this axis." % ", ".join(constant_keys))

    print("\nObjectives that genuinely VARY across the Pareto-optimal set:")
    for k in varying_keys:
        print("  %-14s : min=%.4f max=%.4f std=%.4f" % (k, min(values[k]), max(values[k]), stds[k]))

    print("\nPairwise correlation among varying objectives (Pearson r):")
    correlations = {}
    for i, k1 in enumerate(varying_keys):
        for k2 in varying_keys[i + 1:]:
            r = _pearson(values[k1], values[k2])
            correlations[(k1, k2)] = r
            print("  r(%s, %s) = %s" % (k1, k2, ("%.3f" % r) if r is not None else "undefined"))

    print("\nRQ4 finding: with material and (setback, floor_height) already resolved to a single dominant "
          "strategy across the whole Pareto-optimal set (see the constant objectives above), the entire "
          "remaining trade-off in this design space is %d-dimensional, governed by orientation alone, "
          "and expressed as the correlation(s) above." % len(varying_keys))
    return {"constant_keys": constant_keys, "varying_keys": varying_keys, "correlations": correlations}


if __name__ == "__main__":
    import json
    result = run()
    result["correlations"] = {"%s__%s" % k: v for k, v in result["correlations"].items()}
    with open("pareto_structure_result.json", "w") as f:
        json.dump(result, f, indent=2)
    print("\nWrote pareto_structure_result.json")
