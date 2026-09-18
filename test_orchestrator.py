"""
Fully mocked verification of the multi-agent orchestration loop's
CONTROL FLOW: correct round structure, correct tool-use turn-taking
(including an agent that calls a real evaluation tool mid-turn before
concluding), correct state threading between rounds, and a correctly
computed real Pareto frontier at the end.

What this does NOT verify, and cannot without a live API key: the
actual quality of Claude's design proposals or critiques. The Anthropic
client is replaced with a scripted fake that returns fixed tool calls
in a fixed order; every one of those tool calls, when it targets a real
MCP tool (compare_structural_materials, evaluate_design), is executed
for real against the live MCP server subprocess, so the deterministic
half of the system is exercised exactly as it would be in a live run.
This is the same honesty split used throughout this project series:
deterministic logic is verified for real, agent reasoning is verified
only at the level of "does the loop correctly handle what an agent
returns."

Run with: python test_orchestrator.py
"""

import asyncio
import itertools
import json
from types import SimpleNamespace

from mcp import ClientSession
from mcp.client.stdio import stdio_client, StdioServerParameters

import orchestrator as orch_mod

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


_id_counter = itertools.count(1)


def tool_use_block(name, input_):
    return SimpleNamespace(type="tool_use", name=name, input=input_, id="call_%d" % next(_id_counter))


class ScriptedMessages:
    def __init__(self, script):
        self._script = list(script)

    async def create(self, **kwargs):
        if not self._script:
            raise AssertionError("mock ran out of scripted responses; loop made more API calls than expected")
        content = self._script.pop(0)
        return SimpleNamespace(content=content)


class ScriptedClient:
    def __init__(self, script):
        self.messages = ScriptedMessages(script)


SCRIPT = [
    # 1. Generator: proposes immediately, no exploratory tool call.
    [tool_use_block("propose_design", {
        "rotation_deg": 30.0, "setback_m": 3.5, "floor_height_m": 3.6,
        "material": "mass_timber", "rationale": "test proposal",
    })],
    # 2. Solar Critic: concludes immediately.
    [tool_use_block("submit_critique", {
        "verdict": "acceptable", "concern": "moderate winter shading", "suggested_directive": "none",
    })],
    # 3. Carbon Critic: calls a REAL MCP tool first (compare_structural_materials)...
    [tool_use_block("compare_structural_materials", {"gfa_m2": 20000.0})],
    # 4. ...then concludes after seeing the (real) tool result.
    [tool_use_block("submit_critique", {
        "verdict": "good", "concern": "none", "suggested_directive": "none",
    })],
    # 5. Wind Critic: concludes immediately.
    [tool_use_block("submit_critique", {
        "verdict": "good", "concern": "none", "suggested_directive": "none",
    })],
    # 6. Yield Critic: concludes immediately.
    [tool_use_block("submit_critique", {
        "verdict": "acceptable", "concern": "some corridor trimming", "suggested_directive": "none",
    })],
    # 7. Orchestrator: stops immediately (n_rounds=1 in this test anyway).
    [tool_use_block("submit_directive", {
        "next_round_directive": "n/a", "should_stop": True, "summary": "test round complete",
    })],
]


async def main():
    server_params = StdioServerParameters(command="python", args=["mcp_server.py"])
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            bridge = orch_mod.MCPToolBridge(session)

            client = ScriptedClient(SCRIPT)
            result = await orch_mod.run_study(client, bridge, n_rounds=1)

    check("study ran exactly one round", len(result["history"]) == 1)
    h = result["history"][0]
    check("Generator's proposed rotation reached evaluate_design", h["eval"]["params"]["rotation_deg"] == 30.0)
    check("evaluate_design result is real (has all four objectives)",
          set(h["eval"]["objectives"].keys()) == {"solar_score", "carbon_score", "wind_score", "yield_score"})
    check("all four critic domains present", set(h["critiques"].keys()) == {"solar", "carbon", "wind", "yield"})
    check("Carbon Critic's mid-turn real tool call did not corrupt its final verdict",
          h["critiques"]["carbon"]["verdict"] == "good")
    check("Orchestrator's directive was captured", h["orchestrator"]["summary"] == "test round complete")

    check("Pareto front is non-empty", len(result["pareto_front"]) >= 1)
    check("Pareto front only contains real evaluated objective sets",
          all(set(["solar_score", "carbon_score", "wind_score", "yield_score", "round"]) == set(c.keys())
              for c in result["pareto_front"]))

    print("\n%d passed, %d failed" % (PASS, FAIL))
    if FAIL:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
