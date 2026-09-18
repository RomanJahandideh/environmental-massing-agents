"""
A deterministic parameter sweep over the same design space the
multi-agent orchestrator explores, used two ways:

  1. As a sanity baseline: running the real Pareto-dominance sort over a
     dense, exhaustive grid shows what an agentic search is actually
     trying to approximate with far fewer evaluations (5 rounds vs.
     dozens of grid points), and confirms the four objectives genuinely
     trade off against each other on this real site (if a grid sweep
     found one design dominating everything, there would be nothing for
     four separate critic agents to usefully disagree about).
  2. As the source of the concrete numbers quoted in the README, since
     it requires no API key and produces the same real, verified
     evaluate_design() results the agent loop would.

Run with: python design_space_study.py
"""

import json
from evaluate import evaluate_design
from pareto import pareto_front

ROTATIONS = [0, 15, 30, 45, 60, 75, 90]
MATERIALS = ["concrete", "mass_timber", "steel"]
SETBACK_M = 3.0
FLOOR_HEIGHT_M = 3.5


def run():
    candidates = []
    for rot in ROTATIONS:
        for mat in MATERIALS:
            r = evaluate_design(rotation_deg=rot, setback_m=SETBACK_M,
                                 floor_height_m=FLOOR_HEIGHT_M, material=mat)
            candidates.append(dict(r["objectives"], rotation_deg=rot, material=mat,
                                    floor_count=r["design"]["floor_count"], gfa_m2=r["design"]["gfa_m2"]))

    front = pareto_front(candidates, ["solar_score", "carbon_score", "wind_score", "yield_score"])

    print("Evaluated %d candidates (%d rotations x %d materials)" % (len(candidates), len(ROTATIONS), len(MATERIALS)))
    print("\nrotation | material    | solar | carbon | wind  | yield | floors | GFA(m2)")
    for c in candidates:
        print("%8d | %-11s | %5.2f | %6.2f | %5.2f | %5.2f | %6d | %7.1f" % (
            c["rotation_deg"], c["material"], c["solar_score"], c["carbon_score"],
            c["wind_score"], c["yield_score"], c["floor_count"], c["gfa_m2"]))

    print("\nPareto-optimal designs (%d of %d candidates, none dominated on all four objectives):" % (len(front), len(candidates)))
    for c in front:
        print("  rotation=%d material=%-11s solar=%.2f carbon=%.2f wind=%.2f yield=%.2f" % (
            c["rotation_deg"], c["material"], c["solar_score"], c["carbon_score"], c["wind_score"], c["yield_score"]))

    dominated = [c for c in candidates if c not in front]
    print("\n%d of %d candidates (%.0f%%) are dominated, i.e. some other real, evaluated design "
          "beats them on every objective at once." % (len(dominated), len(candidates), 100.0 * len(dominated) / len(candidates)))

    return {"candidates": candidates, "pareto_front": front}


if __name__ == "__main__":
    result = run()
    with open("design_space_study_result.json", "w") as f:
        json.dump(result, f, indent=2)
    print("\nWrote design_space_study_result.json")
