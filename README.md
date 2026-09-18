# Environmental Massing Agents

A multi-agent computational design system for a real Vancouver view-corridor site: five separate Claude agents (a Generator and four domain Critics — solar, embodied carbon, pedestrian wind, and view-corridor/zoning yield — plus an Orchestrator that synthesizes their critiques) search a real, physically-grounded design space through a genuine **Model Context Protocol (MCP) server**, the same integration pattern documented in Xun Liu's own NeurIPS 2025 paper on MCP-driven parametric modeling for Grasshopper, built here against the official Anthropic MCP Python SDK rather than a simulation of one. Every design an agent proposes is evaluated by real, deterministic geometry and physics, solar-position astronomy, shadow casting, published embodied-carbon benchmarks, a pedestrian-wind screening heuristic, and the same real-corridor sloped-ceiling clip verified in [vancouver-view-corridor-massing](https://github.com/RomanJahandideh/vancouver-view-corridor-massing); no agent is ever asked to compute a number, only to propose, critique, and decide. The result is sorted through a real Pareto-dominance algorithm, not an AI's opinion of "the best one."

**This is a Rhino/Grasshopper study with a live MCP server, not a web app.** See "How to test it" below for exactly what to run and what each command should print or produce.

## Why this, as a fourth project

The first three projects in this series each demonstrated one capability: reading zoning into a form (parametric-massing-generator), answering zoning questions with citations and honest refusal (zoning-literacy-assistant), and computing a single hard geometric constraint correctly with a proven research finding (vancouver-view-corridor-massing). This project asks a harder, genuinely graduate-research-level question none of the first three could: when several real environmental objectives conflict with each other, and with the site's real regulatory geometry, how should a multi-agent AI system explore that trade-off space, and how do you keep every agent's contribution checkable when the underlying problem no longer has one correct answer?

## How to test it

No Rhino installation is required to verify the deterministic core; an `ANTHROPIC_API_KEY` is required only for a live multi-agent run.

```
git clone https://github.com/RomanJahandideh/environmental-massing-agents.git
cd environmental-massing-agents
pip install rhino3dm matplotlib mcp anthropic
```

1. **Run the physics/geometry tests first.** `python test_physics.py` should print 22 checks ending in `PASS`, covering rotation-preserving-area/centroid, two independent closed-form solar-position identities, an exact shadow-length trig check, embodied-carbon arithmetic, the wind-slenderness proxy, and a hand-built Pareto-dominance example with a known-correct answer.
2. **Run the real deterministic design-space sweep.** `python design_space_study.py` evaluates 21 real candidates (7 rotations x 3 structural materials) and prints the real, computed Pareto-optimal subset (see "Findings" below).
3. **Generate the real massing output.** `python generate_output.py` should print `Wrote environmental_massing.3dm` with 18 buildable floors; `python preview_render.py` renders the same geometry, plus the real winter-solstice-noon shadow and the target park point, to `preview.png`, viewable without Rhino.
4. **Start the real MCP server and verify it over the actual protocol.** `python test_mcp_server.py` connects a real `mcp.client.session.ClientSession` to the real server over an in-memory transport (the SDK's own testing pattern) and should print 9 `PASS` lines: the server initializes, advertises its tools, and returns correct results for `generate_massing`, `evaluate_design`, and `compare_structural_materials`.
5. **Verify the multi-agent orchestration loop's control flow.** `python test_orchestrator.py` spawns the real server as a subprocess (the same way Claude Desktop or Claude Code would connect to it) and drives the full five-agent, single-round loop with a scripted stand-in for Claude, so every tool call a script issues, including one agent calling a real MCP tool mid-turn, executes for real. Should print 8 `PASS` lines ending with a real, non-empty Pareto front.
6. **Run a live multi-agent study (optional, needs a key).** `ANTHROPIC_API_KEY=sk-ant-... python orchestrator.py` runs the real, un-scripted five-agent loop for up to 5 rounds against the real MCP server subprocess and prints the full round-by-round history and Pareto front as JSON.
7. **Connect it to a real MCP client.** Point Claude Desktop (or any MCP client) at `python mcp_server.py` in this directory as a stdio server; its tools (`generate_massing`, `evaluate_design`, `compare_structural_materials`) become directly callable from a chat, no orchestrator script required.
8. **In Grasshopper**, paste `grasshopper_component.py` into a GhPython "Script" component (Rhino 8, Python 3 mode) and wire the inputs documented in its own docstring; it shares the exact same tested `clip_halfplane` / `offset_polygon_inward` / `rotate_polygon` functions as everything above, copied over rather than reimplemented.

## The design space and its four objectives

Every candidate is a massing on the real Creekside Park (J1) view-corridor site (the same corridor, apex/axis derivation, and half-plane-clip mechanics as `vancouver-view-corridor-massing`), parameterized by rotation (0-90°, fixed footprint area and centroid, extending that project's RQ2), zoning setback, floor-to-floor height, and structural material. Four objectives, each 0-1, higher is better, are evaluated **deterministically**, never by an agent:

- **`solar_score`** — real sun-position astronomy (Cooper's declination equation, the standard hour-angle solar-position formulation) for Vancouver's actual latitude, cast as a directional shadow (exact for a convex footprint under parallel sunlight) across three representative days, measuring how many daylight hours a fixed target point representing an adjacent park keeps direct sun. This is the same category of metric the City of Vancouver requires in real shadow studies for towers proposed near parks.
- **`carbon_score`** — embodied structural carbon from gross floor area x a published benchmark intensity factor (concrete / mass timber / steel), explicitly labeled as illustrative benchmark figures (in the range reported by, e.g., the Carbon Leadership Forum's embodied-carbon benchmark studies and the widely-cited UBC Brock Commons mass-timber case study), not a project-specific LCA.
- **`wind_score`** — a simplified pedestrian-level wind screening proxy (height-to-base slenderness ratio and frontal wind-facing area, against Vancouver's real dominant southwest storm wind direction), explicitly labeled as an early massing-stage heuristic, not CFD or a wind-tunnel study.
- **`yield_score`** — the fraction of the requested candidate floor count that actually survives the real sloped view-corridor ceiling and zoning setback, extending RQ1/RQ2 of `vancouver-view-corridor-massing` into a per-candidate optimization objective instead of a single fixed example.

## The multi-agent architecture

Five Claude agents, each with a narrow role and its own system prompt, run every round:

| Agent | Sees | Concludes by calling |
|---|---|---|
| Generator | the round's directive + prior history | `propose_design` (rotation, setback, floor height, material, rationale) |
| Solar Critic | only the solar-access result | `submit_critique` |
| Carbon Critic | only the embodied-carbon result (may call `compare_structural_materials` first) | `submit_critique` |
| Wind Critic | only the wind-screening result | `submit_critique` |
| Yield Critic | only the corridor/zoning yield result | `submit_critique` |
| Orchestrator | the design + all four critiques | `submit_directive` (next round's instruction, or stop) |

Every agent's tool access comes from **one real, live MCP session**, connected as a subprocess over stdio, the same way a real MCP client (Claude Desktop, Claude Code) connects, running the exact server verified in `test_mcp_server.py`. Anthropic's native tool-use, not a JSON-prefill trick, drives both the evaluation-tool calls and each agent's own structured final answer (`propose_design` / `submit_critique` / `submit_directive`), since a long agentic loop with several real tools in play is exactly the case tool-use exists for. After the study, the actually-evaluated candidates (never re-scored by any agent) are passed through a real, hand-verified Pareto-dominance sort (`pareto.py`): **which designs are Pareto-optimal is math, not a model's opinion.** Only the Orchestrator's closing summary of the trade-off is generated text.

## Findings from the real deterministic sweep

`design_space_study.py` evaluates 21 real candidates and computes their real Pareto front (see "How to test it," step 2, for the exact numbers on any given run):

- **Material choice turned out to be dominant, not a trade-off, in this model.** Because embodied-carbon intensity is independent of the other three objectives at fixed GFA, mass timber wins the carbon objective with zero cost anywhere else, so every concrete/steel candidate is dominated by the mass-timber candidate at the same rotation (14 of 21 candidates, 67%, are dominated for exactly this reason). Not every axis of a "multi-objective" design space is actually a trade-off; this sweep shows one that provably isn't, which is itself a useful, checkable finding, not the more expected result.
- **Orientation is where the real trade-off lives.** Among the 7 mass-timber candidates (one per rotation, all Pareto-optimal), the wind score improves as rotation increases toward 90° while the corridor/zoning yield score falls, a genuine, quantified trade-off between pedestrian wind performance and buildable floor area recovered under the real sloped ceiling, directly extending the rotation-invariance finding (RQ2) of `vancouver-view-corridor-massing`: GFA stays almost constant across rotation there, but *which* objectives that fixed GFA trades against does vary, which the single-objective RQ2 study could not have shown on its own.

## Research grounding

- **[MCP-Driven Parametric Modeling: Integrating LLM Agents into Architectural and Landscape Design Workflows](https://openreview.net/pdf/ec165821c588ee91f6f1ca8a56021d465b91e3f2.pdf)** (Liu & Tian, NeurIPS 2025 Creative AI Track) — the direct reference point and the reason this project uses the real MCP protocol rather than a bespoke tool-calling scheme: LLM agents driving parametric modeling through structured, executable commands. This project extends that pattern from a single agent issuing commands to five agents with distinct roles negotiating a multi-objective outcome through the same protocol.
- Multi-agent LLM design-critique patterns (generator/critic/orchestrator role separation) follow the same reviewer-agent discipline as `parametric-massing-generator`'s independent review pass and `zoning-literacy-assistant`'s retrieve/synthesize/verify pipeline, generalized here from one reviewer checking one output to four specialized reviewers negotiating a genuine multi-objective trade-off.
- Multi-objective Pareto-based design-space exploration in architecture follows the same family of methodology referenced in `vancouver-view-corridor-massing`'s own research grounding (e.g. *Enabling Optimisation-based Exploration for Building Massing Design*), here using an exact combinatorial dominance sort over a small, fully-evaluated real design space rather than a population-based metaheuristic.
- Real, published embodied-carbon benchmark ranges (Carbon Leadership Forum embodied-carbon benchmark studies; the UBC Brock Commons mass-timber case study) ground `carbon.py`'s intensity factors; Environment and Climate Change Canada regional climate normals ground the prevailing wind direction used in `wind.py`.

## What's a placeholder, and why, keeping uncertainty visible

`BASE_ELEV_M` / `SLOPE` (the view-corridor ceiling) carry forward unchanged from `vancouver-view-corridor-massing`, labeled placeholders there for the same reason: the open City dataset publishes corridor geometry, not per-site elevation limits, and the City's own guidance is to confirm site-specific implications directly. `carbon.py`'s intensity factors are illustrative published-benchmark midpoints, not a project-specific life-cycle assessment. `wind.py`'s slenderness/frontal-area screening is an early-stage geometric proxy, explicitly not CFD or a wind-tunnel study. `solar.py`'s single-target-point shadow test is a simplified version of the area-weighted shadow-fraction metric used in full rezoning shadow studies. None of these are presented as more certain than they are; each module's own docstring states exactly what it is a simplified proxy for, the same discipline `zoning-literacy-assistant` applies to "not covered" versus a grounded answer.

## How it works

1. **Deterministic core** (`geometry_core.py`, `massing.py`): the corridor apex/axis derivation, half-plane-clip zoning offset, and per-floor sloped-ceiling trim are copied unchanged from the tested `vancouver-view-corridor-massing` implementation; `rotate_polygon` (new, verified to preserve area and centroid) parameterizes footprint orientation for the search.
2. **Four evaluators** (`solar.py`, `carbon.py`, `wind.py`) plus `evaluate.py`, which combines them with the corridor/zoning yield into one `evaluate_design()` call, the single source of truth both the MCP server and the orchestrator use.
3. **MCP server** (`mcp_server.py`): wraps `generate_massing`, `evaluate_design`, and `compare_structural_materials` as real MCP tools using the official Anthropic MCP Python SDK. Adds no new logic, only protocol plumbing over already-tested functions.
4. **Multi-agent orchestrator** (`orchestrator.py`): five Claude agents, tool-use-driven, sharing one live MCP session, iterating for up to 5 rounds.
5. **Pareto sort** (`pareto.py`): deterministic dominance comparison over every design actually evaluated during a run.
6. **Rhino output** (`generate_output.py`, `preview_render.py`, `grasshopper_component.py`): a real, structurally verified `.3dm` for a representative Pareto-optimal design, a matplotlib preview showing the plan, the real winter-solstice-noon shadow, and the trimmed section profile, and a Grasshopper-native version of the same tested geometry.

## What's tested, and what isn't

`test_physics.py` independently verifies, before anything is built on top of it: `rotate_polygon`'s area/centroid preservation, two closed-form solar-position identities (equinox and solstice solar-noon altitude against Vancouver's real latitude) plus an exact shadow-length trig check, the carbon module's arithmetic and material ranking, the wind module's slenderness ranking and threshold flag, and a hand-built 4-point Pareto-dominance example with a known-correct answer (22 checks, all passing). `test_mcp_server.py` verifies the real MCP server over the SDK's own in-memory client/server test transport (9 checks): correct initialization, correct tool advertisement, and correct results from every tool, including that an unknown tool call comes back as a clean protocol error rather than a hang or crash. `test_orchestrator.py` spawns the real server as a subprocess, the same transport a real MCP client uses, and drives the complete five-agent control flow with a scripted stand-in for Claude (8 checks): correct round structure, correct state threading from the Generator's proposal through to the real `evaluate_design` call, an agent that calls a real MCP tool mid-turn before concluding, and a correctly computed, non-empty, real Pareto front at the end. Running this subprocess transport for real is also what caught and fixed a genuine bug: a stray `print()` in `viewcone_data.py`'s network-fallback path was polluting the MCP stdio channel (which must carry pure JSON-RPC) until it was redirected to stderr, a failure the faster in-memory transport used by `test_mcp_server.py` could not have caught on its own.

`orchestrator.py`'s live, un-scripted multi-round run (`python orchestrator.py`) requires `ANTHROPIC_API_KEY` and was not executed in the environment this repository was authored in, no key was available there. It is written against the documented Anthropic Messages API tool-use format and exercises the identical control-flow path `test_orchestrator.py` already verified end-to-end; only the actual content of Claude's proposals and critiques is unverified, not the loop, the tool wiring, or the Pareto computation, flagged honestly rather than presented as a completed live run, the same standard applied to `vancouver-view-corridor-massing`'s `ai_directed_recommendation.py`. `grasshopper_component.py`'s `extrude_polygon_brep` calls `Rhino.Geometry.Extrusion.Create`, available only inside actual Rhino; written against the documented signature and fed the same tested trimmed-footprint data that produced `environmental_massing.3dm`, but not itself executed.

## Run it locally

```
pip install rhino3dm matplotlib mcp anthropic
python test_physics.py && python test_mcp_server.py && python test_orchestrator.py
python design_space_study.py
python generate_output.py && python preview_render.py
```
