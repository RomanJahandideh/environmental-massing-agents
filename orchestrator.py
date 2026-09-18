"""
Multi-agent orchestration loop.

Five distinct Claude agents, each with a narrow role and its own system
prompt, collaborate over several rounds to explore the massing/
environment design space defined in massing.py / evaluate.py:

  - Generator        proposes the next candidate's rotation, setback,
                      floor height, and structural material.
  - Solar Critic      reviews only the solar-access result.
  - Carbon Critic      reviews only the embodied-carbon result.
  - Wind Critic         reviews only the pedestrian-wind result.
  - Yield Critic        reviews only the view-corridor/zoning GFA yield.
  - Orchestrator      reads all four critiques and issues the next
                      round's directive, or ends the study.

Every agent gets its deterministic-tool access from a single, real,
long-lived MCP session, connected the same way a real MCP client
(Claude Desktop, Claude Code) connects: as a subprocess over stdio,
running the exact server verified in test_mcp_server.py. No agent is
ever asked to compute a metric itself; every number in every prompt
this script builds came from a tool call.

Each agent concludes its turn by calling a dedicated "final" tool
(propose_design / submit_critique / submit_directive) rather than by
being parsed out of free text, the same structured-output discipline as
the JSON-prefill technique used in the other three projects, done here
through Anthropic's native tool-use instead, since a long agentic loop
with several real evaluation tools in play is exactly the case
tool-use, not prompt-engineered JSON, is built for.

At the end, the actually-evaluated candidates (never re-scored by an
agent) are passed through pareto.py's deterministic dominance sort.
Which designs are Pareto-optimal is math, not a model's opinion; only
the Orchestrator's closing summary of the trade-off is generated text.

Requires ANTHROPIC_API_KEY to run for real (`python orchestrator.py`).
See test_orchestrator.py for a fully mocked run that verifies this
entire control flow, prompt construction, and the real Pareto
computation without needing a live key, and README.md's "What's tested,
and what isn't" for exactly what that does and doesn't prove.
"""

import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

from pareto import pareto_front

MODEL = "claude-sonnet-5"
OBJECTIVE_KEYS = ["solar_score", "carbon_score", "wind_score", "yield_score"]

GENERATOR_SYSTEM = """You are the Generator agent in a multi-agent computational design \
study of a real Vancouver view-corridor development site (the Creekside Park / J1 \
corridor). Your job each round is to propose ONE candidate massing by choosing a \
rotation angle (0-90 degrees, the footprint's fixed area and centroid do not change, \
only orientation), a zoning setback (2-6m), a floor-to-floor height (3.0-4.2m), and a \
structural material (concrete, mass_timber, or steel). Read the round directive you are \
given, and any prior-round results, then propose a genuinely different candidate that \
responds to that directive. Conclude by calling propose_design. Do not call any \
evaluation tool yourself; evaluation happens after you propose."""

CRITIC_SYSTEMS = {
    "solar": """You are the Solar Critic agent. You review ONLY the solar-access result \
for a proposed design (hours of direct sun kept on the adjacent park across three \
representative days). Call evaluate_design yourself if you need to confirm a number, \
then call submit_critique with your verdict (good / acceptable / concerning), a one- \
sentence concern (or "none"), and a suggested_directive for what the Generator should \
try next if you are concerned, focused only on solar access.""",
    "carbon": """You are the Carbon Critic agent. You review ONLY the embodied-carbon \
result for a proposed design's chosen structural material. You may call \
compare_structural_materials to check whether a different material would meaningfully \
reduce embodied carbon at this design's gross floor area. Call submit_critique with \
your verdict, a one-sentence concern, and a suggested_directive focused only on \
structural material / carbon.""",
    "wind": """You are the Wind Critic agent. You review ONLY the pedestrian-level wind \
screening result (slenderness ratio and downwash risk flag) for a proposed design. \
This is a simplified geometric proxy, not CFD, say so if relevant. Call submit_critique \
with your verdict, a one-sentence concern, and a suggested_directive focused only on \
massing proportion / wind.""",
    "yield": """You are the Yield Critic agent. You review ONLY how much of the \
requested floor count actually survives the real view-corridor sloped ceiling and \
zoning setback (yield_score = achieved floors / requested floors). Call submit_critique \
with your verdict, a one-sentence concern, and a suggested_directive focused only on \
orientation/setback choices that would recover more compliant floor area.""",
}

ORCHESTRATOR_SYSTEM = """You are the Orchestrator agent. You receive one proposed \
design's full evaluation and four independent critiques (solar, carbon, wind, yield). \
Weigh the trade-offs across all four, they will often conflict, and decide what the \
Generator should try in the next round, or that the study has explored enough rounds \
and should stop. Call submit_directive with next_round_directive (a concrete, specific \
instruction for the Generator), should_stop (true only once at least 3 rounds have run \
AND further rounds seem unlikely to change the Pareto-optimal set), and a one-paragraph \
summary of this round's trade-off."""

FINAL_TOOLS = {
    "generator": {
        "name": "propose_design",
        "description": "Propose the next candidate design's parameters.",
        "input_schema": {
            "type": "object",
            "properties": {
                "rotation_deg": {"type": "number", "minimum": 0, "maximum": 90},
                "setback_m": {"type": "number", "minimum": 2, "maximum": 6},
                "floor_height_m": {"type": "number", "minimum": 3.0, "maximum": 4.2},
                "material": {"type": "string", "enum": ["concrete", "mass_timber", "steel"]},
                "rationale": {"type": "string"},
            },
            "required": ["rotation_deg", "setback_m", "floor_height_m", "material", "rationale"],
        },
    },
    "critic": {
        "name": "submit_critique",
        "description": "Submit this critic's domain-specific verdict on a proposed design.",
        "input_schema": {
            "type": "object",
            "properties": {
                "verdict": {"type": "string", "enum": ["good", "acceptable", "concerning"]},
                "concern": {"type": "string"},
                "suggested_directive": {"type": "string"},
            },
            "required": ["verdict", "concern", "suggested_directive"],
        },
    },
    "orchestrator": {
        "name": "submit_directive",
        "description": "Synthesize all critiques into the next round's directive, or stop the study.",
        "input_schema": {
            "type": "object",
            "properties": {
                "next_round_directive": {"type": "string"},
                "should_stop": {"type": "boolean"},
                "summary": {"type": "string"},
            },
            "required": ["next_round_directive", "should_stop", "summary"],
        },
    },
}


class MCPToolBridge:
    """Wraps one live MCP ClientSession: sources Anthropic-format tool
    schemas directly from the real server (no hand-duplicated schema),
    and executes tool_use calls against it."""

    def __init__(self, session):
        self.session = session
        self._tools_cache = None

    async def anthropic_tools(self):
        if self._tools_cache is None:
            listing = await self.session.list_tools()
            self._tools_cache = [
                {"name": t.name, "description": t.description, "input_schema": t.input_schema}
                for t in listing.tools
            ]
        return self._tools_cache

    async def call(self, name, args):
        result = await self.session.call_tool(name, args)
        return json.loads(result.content[0].text)


async def run_agentic_turn(client, system, user_text, mcp_tools, final_tool, bridge, max_rounds=6):
    """Generic tool-use loop for one agent's turn: the agent may call any
    of mcp_tools any number of times, and must conclude by calling
    final_tool exactly once. Returns final_tool's structured input."""
    tools = mcp_tools + [final_tool]
    messages = [{"role": "user", "content": user_text}]
    for _ in range(max_rounds):
        resp = await client.messages.create(
            model=MODEL, max_tokens=1024, system=system, tools=tools, messages=messages,
        )
        tool_uses = [b for b in resp.content if getattr(b, "type", None) == "tool_use"]
        if not tool_uses:
            raise RuntimeError("agent turn ended without a tool call: %r" % (resp.content,))
        messages.append({"role": "assistant", "content": resp.content})

        final_payload = None
        tool_results = []
        for tu in tool_uses:
            if tu.name == final_tool["name"]:
                final_payload = tu.input
                tool_results.append({"type": "tool_result", "tool_use_id": tu.id, "content": "received"})
            else:
                result = await bridge.call(tu.name, tu.input)
                tool_results.append({"type": "tool_result", "tool_use_id": tu.id, "content": json.dumps(result)})
        messages.append({"role": "user", "content": tool_results})

        if final_payload is not None:
            return final_payload
    raise RuntimeError("agent exceeded max_rounds without calling %s" % final_tool["name"])


async def run_study(client, bridge, n_rounds=5):
    """The full multi-agent loop. `client` is an Anthropic AsyncClient
    (or a compatible mock, see test_orchestrator.py). `bridge` is an
    MCPToolBridge over a live session. Returns the round-by-round
    history and the real Pareto-optimal subset of every design actually
    evaluated during the run."""
    mcp_tools = await bridge.anthropic_tools()
    history = []
    directive = (
        "Start from a baseline design (rotation 0deg, 3m setback, 3.5m floor height, "
        "mass_timber) and explore trade-offs across solar access to the adjacent park, "
        "embodied carbon, pedestrian wind comfort, and GFA yield under the real view "
        "corridor."
    )

    for round_i in range(n_rounds):
        proposal = await run_agentic_turn(
            client, GENERATOR_SYSTEM,
            "Round %d directive: %s" % (round_i + 1, directive),
            mcp_tools, FINAL_TOOLS["generator"], bridge,
        )

        eval_result = await bridge.call("evaluate_design", {
            "rotation_deg": proposal["rotation_deg"], "setback_m": proposal["setback_m"],
            "floor_height_m": proposal["floor_height_m"], "material": proposal["material"],
        })

        critiques = {}
        for domain, system in CRITIC_SYSTEMS.items():
            critiques[domain] = await run_agentic_turn(
                client, system,
                "Evaluated design this round: %s" % json.dumps(eval_result),
                mcp_tools, FINAL_TOOLS["critic"], bridge,
            )

        orch = await run_agentic_turn(
            client, ORCHESTRATOR_SYSTEM,
            "Design: %s\nCritiques: %s" % (json.dumps(eval_result), json.dumps(critiques)),
            mcp_tools, FINAL_TOOLS["orchestrator"], bridge,
        )

        history.append({
            "round": round_i + 1, "proposal": proposal, "eval": eval_result,
            "critiques": critiques, "orchestrator": orch,
        })

        if orch["should_stop"] and round_i >= 2:
            break
        directive = orch["next_round_directive"]

    candidates = [dict(h["eval"]["objectives"], round=h["round"]) for h in history]
    front = pareto_front(candidates, OBJECTIVE_KEYS)
    return {"history": history, "pareto_front": front}


async def main():
    import anthropic  # imported lazily: only required for a real, live run

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit("Set ANTHROPIC_API_KEY to run a live multi-agent study.")

    client = anthropic.AsyncAnthropic()
    server_params = StdioServerParameters(command="python", args=["mcp_server.py"])
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            bridge = MCPToolBridge(session)
            result = await run_study(client, bridge, n_rounds=5)

    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
