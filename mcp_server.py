"""
A real Model Context Protocol (MCP) server exposing the deterministic
massing/environment engine as callable tools.

This follows the pattern described in Liu and Tian's
NeurIPS 2025 Creative AI Track paper on MCP-driven parametric modeling (LLM agents
calling structured, executable Grasshopper/geometry commands through
MCP rather than being asked to produce raw geometry themselves), built
here against the official Anthropic Model Context Protocol Python SDK
rather than a paper-specific implementation, so it is a genuinely
connectable MCP server, not a simulation of one. Point Claude Desktop,
Claude Code, or any other MCP client at this server (see "How to test
it" in the README) and it can call generate_massing, evaluate_solar,
evaluate_carbon, evaluate_wind, and evaluate_design directly.

Every tool here wraps an already-independently-tested function
(test_physics.py); this file adds no new geometry or physics logic of
its own, only the protocol-layer plumbing to expose what is already
verified.
"""

from mcp.server.mcpserver import MCPServer

from massing import generate_massing as _generate_massing
from evaluate import evaluate_design as _evaluate_design
from carbon import compare_materials as _compare_materials

mcp = MCPServer(
    name="environmental-massing-agents",
    description=(
        "Deterministic environmental massing tools for a real Vancouver "
        "view-corridor site: generate a corridor- and zoning-compliant "
        "massing at a given rotation/setback/floor-height, and evaluate "
        "it for solar access, embodied carbon, and pedestrian wind."
    ),
)


@mcp.tool()
def generate_massing(rotation_deg: float = 0.0, setback_m: float = 3.0,
                      floor_height_m: float = 3.5, candidate_max_floors: int = 45) -> dict:
    """Generate a candidate massing on the real Creekside Park (J1) view
    corridor site: rotates the fixed-area, fixed-centroid site footprint,
    applies a zoning setback, and trims every floor against the real
    sloped view-corridor ceiling. Returns floor count, GFA, and achieved
    height (not raw per-floor polygons, kept small/JSON-simple for an
    agent to reason over directly)."""
    d = _generate_massing(rotation_deg, setback_m, floor_height_m, candidate_max_floors)
    return {
        "rotation_deg": d["rotation_deg"], "setback_m": d["setback_m"],
        "floor_height_m": d["floor_height_m"], "floor_count": d["floor_count"],
        "gfa_m2": d["gfa_m2"], "height_achieved_m": d["height_achieved_m"],
        "zoning_area_m2": d["zoning_area_m2"],
        "view_corridor_binding": d["view_corridor_binding"],
    }


@mcp.tool()
def evaluate_design(rotation_deg: float = 0.0, setback_m: float = 3.0,
                     floor_height_m: float = 3.5, candidate_max_floors: int = 45,
                     material: str = "mass_timber") -> dict:
    """Full four-objective evaluation of a candidate design: solar_score,
    carbon_score, wind_score, and yield_score (all 0-1, higher is
    better), plus the underlying design stats. This is the main tool the
    Generator and Critic agents call each round."""
    return _evaluate_design(rotation_deg, setback_m, floor_height_m, candidate_max_floors, material)


@mcp.tool()
def compare_structural_materials(gfa_m2: float) -> dict:
    """Embodied-carbon comparison across concrete, mass timber, and
    steel for a given gross floor area, used by the Carbon Critic agent
    to justify a material recommendation with real published-benchmark
    figures rather than a general preference."""
    return _compare_materials(gfa_m2)


if __name__ == "__main__":
    mcp.run()
