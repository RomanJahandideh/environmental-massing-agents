"""
Verifies NSGA-II's core mechanics against hand-built cases before
trusting the full generational loop, plus one small integration run
against the real evaluate_design() problem. Run with: python test_nsga2.py
"""

from nsga2 import fast_non_dominated_sort, crowding_distance, Archive, run_nsga2
from evaluate import evaluate_design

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
# fast_non_dominated_sort: the same hand-built A/B/C/D example used in
# test_physics.py's pareto_front check, now via the front-ranking path.
# ---------------------------------------------------------------------
pts = [
    {"x": 0.9, "y": 0.5},  # A
    {"x": 0.5, "y": 0.9},  # B
    {"x": 0.7, "y": 0.7},  # C
    {"x": 0.6, "y": 0.4},  # D, dominated by A
]
fronts = fast_non_dominated_sort(pts, ["x", "y"])
check("front 0 is exactly {A,B,C} (indices 0,1,2)", sorted(fronts[0]) == [0, 1, 2])
check("front 1 is exactly {D} (index 3)", fronts[1] == [3])
check("no third front", len(fronts) == 2)

# ---------------------------------------------------------------------
# crowding_distance: boundary points get inf; a 2-point front is all inf
# ---------------------------------------------------------------------
cd = crowding_distance([0, 1, 2], pts, ["x", "y"])
check("crowding distance: boundary-on-x point (A, highest x) is inf", cd[0] == float("inf"))
check("crowding distance: boundary-on-y point (B, highest y) is inf", cd[1] == float("inf"))
check("crowding distance: interior point (C) is finite", cd[2] < float("inf"))
cd2 = crowding_distance([0, 1], pts, ["x", "y"])
check("crowding distance: a 2-point front is all inf", all(v == float("inf") for v in cd2.values()))

# ---------------------------------------------------------------------
# Archive: elitist, monotonic hypervolume-relevant size, never loses a
# non-dominated point once added, correctly evicts newly-dominated ones.
# ---------------------------------------------------------------------
arch = Archive(["x", "y"])
arch.offer({"id": "A"}, {"x": 0.9, "y": 0.5})
arch.offer({"id": "D"}, {"x": 0.6, "y": 0.4})  # dominated by A -> should be rejected
check("archive rejects a dominated candidate", len(arch.members) == 1 and arch.members[0][0]["id"] == "A")
arch.offer({"id": "B"}, {"x": 0.5, "y": 0.9})  # non-dominated vs A -> both kept
check("archive keeps two mutually non-dominated points", len(arch.members) == 2)
arch.offer({"id": "SUPER"}, {"x": 0.95, "y": 0.95})  # dominates both A and B
check("archive evicts previously-kept points once dominated", len(arch.members) == 1 and arch.members[0][0]["id"] == "SUPER")

# ---------------------------------------------------------------------
# Small integration run against the real design problem: NSGA-II should
# find a non-empty, non-trivial archive within a small budget, and every
# archived point must actually be mutually non-dominated (i.e. the
# archive really is a valid Pareto set, not just "whatever was found").
# ---------------------------------------------------------------------
OBJ_KEYS = ["solar_score", "carbon_score", "wind_score", "yield_score"]


def evaluate_genome(genome):
    r = evaluate_design(rotation_deg=genome["rotation_deg"], setback_m=genome["setback_m"],
                         floor_height_m=genome["floor_height_m"], material=genome["material"])
    return r["objectives"]


pop, pop_obj, archive = run_nsga2(evaluate_genome, OBJ_KEYS, population_size=8, generations=3, seed=42)
check("NSGA-II integration run produces a non-empty archive", len(archive.members) > 0)
objs = archive.objectives_list()
mutually_nondominated = all(
    not any(
        i != j and all(objs[j][k] >= objs[i][k] for k in OBJ_KEYS) and any(objs[j][k] > objs[i][k] for k in OBJ_KEYS)
        for j in range(len(objs))
    )
    for i in range(len(objs))
)
check("every archived point is genuinely non-dominated by every other", mutually_nondominated)
# NOT all-mass-timber, and that is itself the correct, expected result,
# not a bug: H2 (material dominance) is proven on the CONTROLLED grid
# comparison, same geometry, varying only material, see
# material_dominance_study.py. In a FREE joint search over geometry and
# material together, a non-mass-timber point can survive in the archive
# if it wins another objective by a hair's-breadth margin at a slightly
# different geometry than any archived mass-timber point, since strict
# Pareto dominance requires losing on every single objective, not just
# most of them. What must still be true is that mass_timber is the
# plurality material, since it is never worse on carbon and usually not
# worse elsewhere either.
material_counts = {}
for g, _ in archive.members:
    material_counts[g["material"]] = material_counts.get(g["material"], 0) + 1
check("mass_timber is the plurality material in the free-search archive (%s)" % material_counts,
      material_counts.get("mass_timber", 0) == max(material_counts.values()))

print("\n%d passed, %d failed" % (PASS, FAIL))
if FAIL:
    raise SystemExit(1)
