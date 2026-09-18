"""
Deterministic Pareto-dominance sort over evaluated design candidates.

This is standard multi-objective-optimization math (pairwise dominance
comparison), not an AI judgment call: a candidate A dominates candidate
B if A is at least as good as B on every objective and strictly better
on at least one. The Pareto-optimal set is every candidate not
dominated by any other. The orchestrator's Orchestrator agent chooses
which Pareto-optimal design to present as its final recommendation and
explains the trade-off in words, but which designs ARE Pareto-optimal
is computed here, deterministically, and is not something any agent is
asked to judge.

Verified in test_physics.py against a hand-built 4-point example with a
known correct Pareto set.
"""


def dominates(a, b, objective_keys):
    at_least_as_good = all(a[k] >= b[k] for k in objective_keys)
    strictly_better = any(a[k] > b[k] for k in objective_keys)
    return at_least_as_good and strictly_better


def pareto_front(candidates, objective_keys):
    """candidates: list of dicts each containing the given objective_keys
    (e.g. each candidate's 'objectives' dict from evaluate_design).
    Returns the subset of candidates not dominated by any other."""
    front = []
    for i, c in enumerate(candidates):
        dominated = False
        for j, other in enumerate(candidates):
            if i == j:
                continue
            if dominates(other, c, objective_keys):
                dominated = True
                break
        if not dominated:
            front.append(c)
    return front
