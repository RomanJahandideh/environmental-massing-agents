"""
Combines the four deterministic objectives into a single evaluation
call. This is the function both the MCP server's evaluate_design tool
and the orchestrator's per-round evaluation step call, so there is
exactly one implementation of "what a design scores", not a version
duplicated between the protocol layer and the agent loop.

Four objectives, each 0-1, higher is better, deliberately NOT collapsed
into one weighted number: multi-objective optimization loses information
the moment objectives are scalarized, which is exactly why the
orchestrator's final step is a real Pareto-dominance sort (pareto.py)
rather than "pick the highest average score".

  - solar_score:  fraction of a 12-daylight-hour reference day the
                   adjacent target point keeps direct sun, averaged
                   across the three representative days (solar.py)
  - carbon_score: inverse-normalized embodied carbon intensity for the
                   chosen structural material (carbon.py)
  - wind_score:   inverse-normalized pedestrian-wind screening proxy
                   (wind.py)
  - yield_score:  fraction of the requested candidate floor count that
                   actually survives the real view-corridor sloped
                   ceiling plus zoning setback, extending RQ1/RQ2 of
                   vancouver-view-corridor-massing into a per-candidate
                   optimization objective (massing.py)
"""

from massing import generate_massing
from solar import evaluate_solar
from carbon import evaluate_carbon
from wind import evaluate_wind


def evaluate_design(rotation_deg=0.0, setback_m=3.0, floor_height_m=3.5,
                     candidate_max_floors=45, material="mass_timber"):
    design = generate_massing(rotation_deg, setback_m, floor_height_m, candidate_max_floors)

    solar = evaluate_solar(design["ground_footprint"], design["height_achieved_m"], design["target_point"])
    carbon = evaluate_carbon(design["gfa_m2"], material)
    wind = evaluate_wind(design["ground_footprint"], design["height_achieved_m"])
    yield_score = round(design["floor_count"] / candidate_max_floors, 4)

    return {
        "params": {
            "rotation_deg": rotation_deg, "setback_m": setback_m,
            "floor_height_m": floor_height_m, "material": material,
            "candidate_max_floors": candidate_max_floors,
        },
        "design": {
            "floor_count": design["floor_count"],
            "gfa_m2": design["gfa_m2"],
            "height_achieved_m": design["height_achieved_m"],
            "view_corridor_binding": design["view_corridor_binding"],
        },
        "objectives": {
            "solar_score": solar["score"],
            "carbon_score": carbon["score"],
            "wind_score": wind["score"],
            "yield_score": yield_score,
        },
        "detail": {"solar": solar, "carbon": carbon, "wind": wind},
    }
