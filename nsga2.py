"""
A real implementation of NSGA-II (Deb et al., 2002), the standard
elitist multi-objective evolutionary algorithm, the same family of
method cited in this repository's own research grounding (evolutionary/
optimization-based massing exploration in Rhino-Grasshopper). Used here
as a verifiable, fully deterministic-to-inspect stand-in for what a
directed multi-agent search is trying to approximate: propose
candidates, evaluate them for real, keep what's promising, discard what
another real candidate already beats on every objective, and repeat,
without needing a live LLM call to test whether that strategy actually
outperforms brute force on this real design space (RQ1 in README.md).

Genome: (rotation_deg, setback_m, floor_height_m, material_index).
Fitness: the four real evaluate_design() objectives, maximized.

Core mechanics, each verified independently in test_nsga2.py before
being trusted inside the generational loop:
  - fast_non_dominated_sort: standard O(MN^2) ranking into fronts
  - crowding_distance: standard per-front diversity measure, boundary
    points get infinite distance so they are never discarded first
  - binary tournament selection on (rank, then crowding distance)
  - simulated-binary crossover (SBX) for the three continuous genes,
    uniform crossover for the discrete material gene
  - polynomial mutation for continuous genes, random-reset mutation for
    the material gene
"""

import random

from pareto import dominates as _dominates

MATERIALS = ["concrete", "mass_timber", "steel"]
BOUNDS = {
    "rotation_deg": (0.0, 90.0),
    "setback_m": (2.0, 6.0),
    "floor_height_m": (3.0, 4.2),
}
CONTINUOUS_KEYS = ["rotation_deg", "setback_m", "floor_height_m"]


def random_genome(rng):
    g = {k: rng.uniform(lo, hi) for k, (lo, hi) in BOUNDS.items()}
    g["material"] = rng.choice(MATERIALS)
    return g


def fast_non_dominated_sort(pop_objectives, objective_keys):
    """pop_objectives: list of dicts with objective_keys. Returns a list
    of fronts, each a list of indices into pop_objectives, front 0 =
    non-dominated, front 1 = dominated only by front 0, etc."""
    n = len(pop_objectives)
    dominated_by = [set() for _ in range(n)]   # indices that i dominates
    domination_count = [0] * n                  # how many dominate i
    fronts = [[]]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            if _dominates(pop_objectives[i], pop_objectives[j], objective_keys):
                dominated_by[i].add(j)
            elif _dominates(pop_objectives[j], pop_objectives[i], objective_keys):
                domination_count[i] += 1
        if domination_count[i] == 0:
            fronts[0].append(i)

    k = 0
    while fronts[k]:
        next_front = []
        for i in fronts[k]:
            for j in dominated_by[i]:
                domination_count[j] -= 1
                if domination_count[j] == 0:
                    next_front.append(j)
        k += 1
        fronts.append(next_front)
    fronts.pop()  # last appended is always empty
    return fronts


def crowding_distance(front_indices, pop_objectives, objective_keys):
    """Standard NSGA-II crowding distance within one front. Boundary
    individuals (min/max on any objective) get float('inf')."""
    m = len(front_indices)
    dist = {i: 0.0 for i in front_indices}
    if m <= 2:
        return {i: float("inf") for i in front_indices}
    for key in objective_keys:
        ordered = sorted(front_indices, key=lambda i: pop_objectives[i][key])
        lo = pop_objectives[ordered[0]][key]
        hi = pop_objectives[ordered[-1]][key]
        dist[ordered[0]] = float("inf")
        dist[ordered[-1]] = float("inf")
        span = (hi - lo) or 1e-9
        for pos in range(1, m - 1):
            i = ordered[pos]
            prev_v = pop_objectives[ordered[pos - 1]][key]
            next_v = pop_objectives[ordered[pos + 1]][key]
            dist[i] += (next_v - prev_v) / span
    return dist


def _tournament(indices, rank, crowd, rng):
    a, b = rng.choice(indices), rng.choice(indices)
    if rank[a] != rank[b]:
        return a if rank[a] < rank[b] else b
    return a if crowd[a] >= crowd[b] else b


def _sbx_crossover(p1, p2, rng, eta=15.0):
    child = {}
    for key in CONTINUOUS_KEYS:
        x1, x2 = p1[key], p2[key]
        lo, hi = BOUNDS[key]
        if rng.random() < 0.5 and abs(x1 - x2) > 1e-9:
            u = rng.random()
            beta = (2 * u) ** (1 / (eta + 1)) if u <= 0.5 else (1 / (2 * (1 - u))) ** (1 / (eta + 1))
            c = 0.5 * ((1 + beta) * x1 + (1 - beta) * x2)
            child[key] = min(hi, max(lo, c))
        else:
            child[key] = rng.choice([x1, x2])
    child["material"] = rng.choice([p1["material"], p2["material"]])
    return child


def _polynomial_mutation(genome, rng, rate=0.2, eta=20.0):
    out = dict(genome)
    for key in CONTINUOUS_KEYS:
        if rng.random() < rate:
            lo, hi = BOUNDS[key]
            x = out[key]
            u = rng.random()
            delta = (2 * u) ** (1 / (eta + 1)) - 1 if u < 0.5 else 1 - (2 * (1 - u)) ** (1 / (eta + 1))
            out[key] = min(hi, max(lo, x + delta * (hi - lo)))
    if rng.random() < rate:
        out["material"] = rng.choice(MATERIALS)
    return out


class Archive:
    """An unbounded elitist archive of every non-dominated solution ever
    evaluated, used to report a monotonically non-decreasing hypervolume
    trajectory regardless of the raw population's generation-to-
    generation noise, a standard, honest way to report MOO search
    progress (see test_nsga2.py for the monotonicity check)."""

    def __init__(self, objective_keys):
        self.objective_keys = objective_keys
        self.members = []  # list of (genome, objectives)

    def offer(self, genome, objectives):
        dominated_existing = []
        for idx, (g, o) in enumerate(self.members):
            if _dominates(o, objectives, self.objective_keys):
                return  # a current member already beats this candidate
            if _dominates(objectives, o, self.objective_keys):
                dominated_existing.append(idx)
        for idx in reversed(dominated_existing):
            self.members.pop(idx)
        self.members.append((genome, objectives))

    def objectives_list(self):
        return [o for _, o in self.members]


def run_nsga2(evaluate_fn, objective_keys, population_size=20, generations=15, seed=0,
              archive=None, on_eval=None):
    """evaluate_fn(genome) -> objectives dict. Runs a real NSGA-II search
    and returns (final_population_genomes, final_population_objectives,
    archive). If `archive` is given, every evaluation is offered to it
    (used to build a hypervolume-vs-evaluations trajectory); `on_eval`,
    if given, is called after every single evaluation with the running
    evaluation count, for the same purpose."""
    rng = random.Random(seed)
    if archive is None:
        archive = Archive(objective_keys)

    eval_count = 0

    def evaluate(genome):
        nonlocal eval_count
        obj = evaluate_fn(genome)
        eval_count += 1
        archive.offer(genome, obj)
        if on_eval:
            on_eval(eval_count, archive)
        return obj

    pop = [random_genome(rng) for _ in range(population_size)]
    pop_obj = [evaluate(g) for g in pop]

    for _gen in range(generations):
        fronts = fast_non_dominated_sort(pop_obj, objective_keys)
        rank = {}
        crowd = {}
        for f_i, front in enumerate(fronts):
            cd = crowding_distance(front, pop_obj, objective_keys)
            for i in front:
                rank[i] = f_i
                crowd[i] = cd[i]

        all_idx = list(range(len(pop)))
        offspring = []
        while len(offspring) < population_size:
            i1 = _tournament(all_idx, rank, crowd, rng)
            i2 = _tournament(all_idx, rank, crowd, rng)
            child = _sbx_crossover(pop[i1], pop[i2], rng)
            child = _polynomial_mutation(child, rng)
            offspring.append(child)
        offspring_obj = [evaluate(g) for g in offspring]

        combined = pop + offspring
        combined_obj = pop_obj + offspring_obj
        fronts = fast_non_dominated_sort(combined_obj, objective_keys)

        new_pop, new_obj = [], []
        for front in fronts:
            if len(new_pop) + len(front) <= population_size:
                for i in front:
                    new_pop.append(combined[i])
                    new_obj.append(combined_obj[i])
            else:
                cd = crowding_distance(front, combined_obj, objective_keys)
                remaining = population_size - len(new_pop)
                ranked = sorted(front, key=lambda i: -cd[i])[:remaining]
                for i in ranked:
                    new_pop.append(combined[i])
                    new_obj.append(combined_obj[i])
                break
        pop, pop_obj = new_pop, new_obj

    return pop, pop_obj, archive
