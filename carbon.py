"""
Embodied-carbon evaluator.

Estimates structural embodied carbon (kgCO2e) from a design's gross
floor area and a chosen structural material, using illustrative
benchmark intensity factors drawn from the range commonly reported in
published embodied-carbon literature for mid/high-rise structures
(e.g. the Carbon Leadership Forum's embodied carbon benchmark studies,
and mass-timber-vs-concrete comparisons such as the widely cited UBC
Brock Commons case study, which report mass timber structures at
roughly 25-45% lower structural embodied carbon than an equivalent
concrete structure).

These are explicitly labeled as illustrative benchmark figures, not a
certified life-cycle assessment (LCA) for any specific design; a real
LCA requires a full material takeoff, which is out of scope for a
massing-stage screening tool. The point verified here is not "this
design emits exactly X kgCO2e", it is that the tool can correctly
compare structural material choices against each other using published,
cited, order-of-magnitude-correct figures, the same standard of
evidence as the wind and solar proxies below.
"""

# kgCO2e per m^2 of gross floor area, structure only. Illustrative
# benchmark midpoints, not a project-specific LCA.
CARBON_INTENSITY_KG_PER_M2 = {
    "concrete": 600.0,
    "mass_timber": 350.0,
    "steel": 550.0,
}

# A high intensity factor is worse; normalize against this ceiling to
# produce a 0-1 score where higher is better (lower carbon).
WORST_CASE_KG_PER_M2 = 700.0


def evaluate_carbon(gfa_m2, material="mass_timber"):
    if material not in CARBON_INTENSITY_KG_PER_M2:
        raise ValueError("Unknown material: %s" % material)
    intensity = CARBON_INTENSITY_KG_PER_M2[material]
    total_kg = gfa_m2 * intensity
    score = max(0.0, min(1.0, 1.0 - intensity / WORST_CASE_KG_PER_M2))
    return {
        "material": material,
        "intensity_kg_per_m2": intensity,
        "total_kgco2e": round(total_kg, 1),
        "total_tco2e": round(total_kg / 1000.0, 2),
        "score": round(score, 4),
    }


def compare_materials(gfa_m2):
    """Side-by-side comparison across all modeled materials, used by
    the Carbon Critic agent to justify a material recommendation with
    a concrete number rather than a general preference."""
    results = {m: evaluate_carbon(gfa_m2, m) for m in CARBON_INTENSITY_KG_PER_M2}
    base = results["concrete"]["total_kgco2e"]
    for m, r in results.items():
        r["pct_vs_concrete"] = round(100.0 * (r["total_kgco2e"] - base) / base, 1)
    return results
