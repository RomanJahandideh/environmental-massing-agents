# Environmental Massing Agents

A multi-agent computational design **study**, not just a generator: five Claude agents (a Generator and four domain Critics — solar, embodied carbon, pedestrian wind, and view-corridor/zoning yield — plus an Orchestrator that synthesizes their critiques) negotiate a real, physically-grounded design space through a genuine **Model Context Protocol (MCP) server**, the integration pattern described in Liu and Tian's NeurIPS 2025 Creative AI Track paper on MCP-driven parametric modeling for Grasshopper. This project is independent; it is not affiliated with or endorsed by those authors. On top of that system, this project states four formal research questions and falsifiable hypotheses **before** running anything, then answers every one of them with real, reproducible computation: a real evolutionary multi-objective optimizer (NSGA-II) benchmarked against random sampling with a real performance metric (hypervolume) over 5 random seeds each, a closed-form geometric prediction derived from convex geometry and checked point-by-point against simulation, an exhaustive 1,080-design controlled comparison, and a correlation analysis of the resulting Pareto-optimal set. One hypothesis was falsified in its strict form; that result, and why, is reported here rather than hidden, because a hypothesis that survives contact with real computation only when stated loosely is itself a finding.

**This is a Rhino/Grasshopper study with a live MCP server, not a web app.** See "How to test it" below for exactly what to run and what each command should print or produce.

## Why this, as a fourth project

The first three projects in this series each demonstrated one capability: reading zoning into a form, answering zoning questions with citations and honest refusal, and computing a single hard geometric constraint correctly with a proven research finding. This project asks a harder question none of the first three could, and, unlike a project that stops at "here is a system that runs," it commits to specific, falsifiable predictions about that system's own behavior in advance and then checks them.

## Research questions and hypotheses

Stated before any of the results below were computed:

**RQ1 — Does directed multi-objective search actually help here?** The multi-agent orchestrator is designed to search this space conversationally: propose, evaluate, critique, redirect. NSGA-II, a real, standard, independently-verified evolutionary algorithm, is used as a deterministic, right-now-runnable proxy for that same search strategy (propose → evaluate → keep the promising, discard the dominated → repeat), since it needs no live LLM call to test whether *directed* search of this kind actually beats blind sampling on this specific, real design space.
*H1: at a matched evaluation budget, NSGA-II will reach a 95%-of-reference hypervolume threshold using fewer evaluations, on average, than random sampling.*

**RQ2 — Is structural material ever a genuine trade-off, or does it resolve to one dominant choice?**
*H2: at matched geometry, mass timber will weakly dominate concrete and steel on every tested design, i.e. material will never appear as a real Pareto trade-off variable.*

**RQ3 — Does the achievable floor count under the real sloped view-corridor ceiling follow a closed-form prediction from convex geometry, not just an empirically observed trend?**
*H3: a support-function-based prediction, derived independently of the simulation, will match the simulated floor count within one floor (the unavoidable discretization error) at every tested orientation.*

**RQ4 — Once dominant strategies are factored out, what is the actual shape of what remains?**
*H4 (exploratory, no directional prediction stated in advance): the objectives that still vary across the Pareto-optimal set will show a measurable, not just qualitative, correlation structure.*

## Results

**RQ1 / H1 — partially falsified, refined into a real finding about reliability, not speed.** `search_comparison_study.py` ran an exhaustive 1,080-design reference grid (rotation × setback × floor height × material), then NSGA-II and random sampling, each over 5 seeds at an identical 200-evaluation budget (18.5% of the grid), scored by Monte Carlo hypervolume (independently verified in `test_hypervolume.py` against exact 2D cases first). Random sampling reached the 95%-of-reference threshold in only 1 of 5 seeds (mean 96.6% of reference hypervolume); NSGA-II reached it in 4 of 5 seeds (mean 97.1%). **H1 as strictly stated (fewer evaluations on average) is NOT confirmed**, because random's single success was fast (70 evaluations) and there weren't enough random successes to compare evaluation counts fairly. What the 5-seed comparison does show is a real, measurable reliability advantage for directed search: NSGA-II consistently lands near the reference, random sampling can and does miss it (4 of 5 seeds under 97% of reference). Read alongside RQ3/RQ4 below, this makes sense rather than being a loose end: the true Pareto front here is a smooth, boundary-dominated, effectively low-dimensional manifold, exactly the regime where blind sampling is known to be competitive, so directed search's advantage shows up as consistency, not speed.

**RQ2 / H2 — confirmed exhaustively.** `material_dominance_study.py` compared all three materials at the identical geometry across 200 real geometries (600 evaluations): mass timber weakly dominated concrete and steel on **200/200 (100%)**. (A free joint search over geometry *and* material together, in `nsga2.py`'s own archive, can retain an occasional non-mass-timber point that wins a different objective by a hair's-breadth margin at a *different* geometry than any archived mass-timber point, since strict Pareto dominance requires losing on every objective, not most of them; `test_nsga2.py` checks for and documents this precise, narrower nuance rather than asserting the stronger claim only the controlled comparison actually supports.)

**RQ3 / H3 — confirmed.** `orientation_yield_theory.py` derives, from the fact that `massing.py`'s zoning offset produces an exact smaller rectangle and the corridor ceiling is linear in distance from its apex, a closed-form prediction for floor count using the rectangle's **support function**, `S(θ) = hd·|cos θ| + hw·|sin θ|`, a standard convex-geometry identity, computed *before* comparing to simulation. Checked against 19 simulated orientations: **maximum error was 1 floor, mean absolute error 0.16 floors** — the prediction is derived from geometry alone and matches the independently-computed simulation to within unavoidable floor-height quantization.

**RQ4 — a 1-dimensional trade-off, measured exactly.** `pareto_structure_analysis.py` found `solar_score` and `carbon_score` constant across the entire 10-member reference Pareto-optimal set (both resolved to a single dominant strategy, confirming RQ2 and the min-setback/min-floor-height result from RQ1's reference grid), leaving only `wind_score` and `yield_score` genuinely varying. Their Pearson correlation across the Pareto-optimal set: **r = -1.000**, an exact linear trade-off, which follows directly from RQ3: with every other variable pinned to a dominant strategy, the entire remaining Pareto front is parameterized by orientation alone, a single free variable mapping to a 1-dimensional curve in objective space.

## How to test it

No Rhino installation is required to verify the deterministic core or reproduce every result above; an `ANTHROPIC_API_KEY` is required only for a live multi-agent run.

```
git clone https://github.com/RomanJahandideh/environmental-massing-agents.git
cd environmental-massing-agents
pip install rhino3dm matplotlib mcp anthropic
```

1. **Run the unit tests first.** `python test_physics.py` (22 checks: geometry, two closed-form solar-position identities, an exact shadow-length trig check, carbon/wind arithmetic, a hand-built Pareto-dominance example), `python test_hypervolume.py` (6 checks against an exact hand-computed 2D union-of-rectangles area), and `python test_nsga2.py` (13 checks: non-dominated sorting, crowding distance, the elitist archive, and a small real integration run) should all print all-`PASS`.
2. **Reproduce H2 (material dominance).** `python material_dominance_study.py` runs the 200-geometry controlled comparison and should print `200 / 200 (100.0%)` and `H2 CONFIRMED`. Takes about a second.
3. **Reproduce H3 (the closed-form orientation prediction).** `python orientation_yield_theory.py` prints the predicted-vs-actual floor count table across 19 orientations and should end with `H3 CONFIRMED` and a max error of 1 floor.
4. **Reproduce RQ4 (Pareto structure).** `python pareto_structure_analysis.py` prints which objectives are constant vs varying across the reference Pareto-optimal set and their correlation; should print `r(wind_score, yield_score) = -1.000`.
5. **Reproduce H1 (the search-efficiency study).** `python search_comparison_study.py` runs the full 1,080-design reference grid plus 5 seeds each of random sampling and NSGA-II (about a minute total) and prints the per-seed and summary hypervolume comparison, ending with the refined reliability finding described above.
6. **Start the real MCP server and verify it over the actual protocol.** `python test_mcp_server.py` connects a real `mcp.client.session.ClientSession` to the real server over an in-memory transport and should print 9 `PASS` lines.
7. **Verify the multi-agent orchestration loop's control flow.** `python test_orchestrator.py` spawns the real server as a subprocess (the same way Claude Desktop or Claude Code would connect to it) and drives the full five-agent, single-round loop with a scripted stand-in for Claude, so every tool call executes for real; should print 8 `PASS` lines ending with a real, non-empty Pareto front.
8. **Run a live multi-agent study (optional, needs a key).** `ANTHROPIC_API_KEY=sk-ant-... python orchestrator.py` runs the real, un-scripted five-agent loop for up to 5 rounds against the real MCP server subprocess.
9. **Generate the real massing output.** `python generate_output.py` writes `environmental_massing.3dm` (18 buildable floors); `python preview_render.py` renders the same geometry, plus the real winter-solstice-noon shadow, to `preview.png`.
10. **Connect it to a real MCP client, or wire it into Grasshopper.** Point Claude Desktop at `python mcp_server.py` as a stdio server, or paste `grasshopper_component.py` into a GhPython "Script" component (Rhino 8, Python 3 mode); both share the exact tested geometry above.

## The design space and its four objectives

Every candidate is a massing on the real Creekside Park (J1) view-corridor site (the same corridor, apex/axis derivation, and half-plane-clip mechanics as `vancouver-view-corridor-massing`), parameterized by rotation (0-90°, fixed footprint area and centroid), zoning setback, floor-to-floor height, and structural material. Four objectives, each 0-1, higher is better, are evaluated **deterministically**, never by an agent:

- **`solar_score`** — real sun-position astronomy (Cooper's declination equation, the standard hour-angle solar-position formulation) for Vancouver's actual latitude, cast as a directional shadow (exact for a convex footprint under parallel sunlight) across three representative days, measuring how many daylight hours a fixed target point representing an adjacent park keeps direct sun. The same category of metric the City of Vancouver requires in real shadow studies for towers proposed near parks.
- **`carbon_score`** — embodied structural carbon from gross floor area x a published benchmark intensity factor (concrete / mass timber / steel), explicitly labeled as illustrative benchmark figures, not a project-specific LCA.
- **`wind_score`** — a simplified pedestrian-level wind screening proxy (height-to-base slenderness ratio and frontal wind-facing area, against Vancouver's real dominant southwest storm wind direction), explicitly an early massing-stage heuristic, not CFD or a wind-tunnel study.
- **`yield_score`** — the fraction of the requested candidate floor count that actually survives the real sloped view-corridor ceiling and zoning setback, extending RQ1/RQ2 of `vancouver-view-corridor-massing` into a per-candidate optimization objective.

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

Every agent's tool access comes from **one real, live MCP session**, connected as a subprocess over stdio, the same way a real MCP client (Claude Desktop, Claude Code) connects, running the exact server verified in `test_mcp_server.py`. Anthropic's native tool-use, not a JSON-prefill trick, drives both the evaluation-tool calls and each agent's own structured final answer, since a long agentic loop with several real tools in play is exactly the case tool-use exists for. After a study, the actually-evaluated candidates (never re-scored by any agent) are passed through a real, hand-verified Pareto-dominance sort: **which designs are Pareto-optimal is math, not a model's opinion.**

NSGA-II (`nsga2.py`) exists specifically to make RQ1 answerable without a live agent run: it is the same underlying search strategy the orchestrator performs conversationally, generate a candidate, evaluate it for real, keep what survives dominance, discard what doesn't, repeat, realized as a real, standard, independently-verified algorithm so the question "does this search strategy actually help" has a computed answer today, not one resting on an unexecuted live run.

## Research grounding

- **[MCP-Driven Parametric Modeling: Integrating LLM Agents into Architectural and Landscape Design Workflows](https://openreview.net/pdf/ec165821c588ee91f6f1ca8a56021d465b91e3f2.pdf)** (Liu & Tian, NeurIPS 2025 Creative AI Track) — the direct reference point and the reason this project uses the real MCP protocol. This project extends that pattern from a single agent issuing commands to five agents with distinct roles negotiating a multi-objective outcome through the same protocol.
- **NSGA-II** (Deb, Pratap, Agarwal & Meyarivan, *A Fast and Elitist Multiobjective Genetic Algorithm: NSGA-II*, IEEE Trans. Evolutionary Computation, 2002) — the standard elitist multi-objective evolutionary algorithm, implemented here from its published mechanics (fast non-dominated sorting, crowding distance, elitist survivor selection), and the same family of method already cited in `vancouver-view-corridor-massing`'s own research grounding for optimization-based massing exploration.
- The **hypervolume indicator** as a multi-objective search-quality metric, and Monte Carlo estimation once dimensionality exceeds 2-3 objectives, are standard practice in the multi-objective optimization literature; `hypervolume.py` is verified against an exact closed-form 2D case before being trusted for the real 4-objective comparison.
- Multi-agent LLM design-critique patterns (generator/critic/orchestrator role separation) follow the same reviewer-agent discipline as `parametric-massing-generator`'s independent review pass and `zoning-literacy-assistant`'s retrieve/synthesize/verify pipeline.
- Real, published embodied-carbon benchmark ranges (Carbon Leadership Forum embodied-carbon benchmark studies; the UBC Brock Commons mass-timber case study) ground `carbon.py`'s intensity factors; Environment and Climate Change Canada regional climate normals ground the prevailing wind direction used in `wind.py`.

## What's a placeholder, and why, keeping uncertainty visible

`BASE_ELEV_M` / `SLOPE` (the view-corridor ceiling) carry forward unchanged from `vancouver-view-corridor-massing`, labeled placeholders there for the same reason: the open City dataset publishes corridor geometry, not per-site elevation limits, and the City's own guidance is to confirm site-specific implications directly. This does not weaken RQ3's finding: the support-function derivation holds for *any* linear ceiling slope, the specific placeholder values only set where on that curve this particular site sits. `carbon.py`'s intensity factors are illustrative published-benchmark midpoints, not a project-specific life-cycle assessment. `wind.py`'s slenderness/frontal-area screening is an early-stage geometric proxy, not CFD or a wind-tunnel study. `solar.py`'s single-target-point shadow test is a simplified version of the area-weighted shadow-fraction metric used in full rezoning shadow studies. None of these are presented as more certain than they are.

## How it works

1. **Deterministic core** (`geometry_core.py`, `massing.py`): the corridor apex/axis derivation, half-plane-clip zoning offset, and per-floor sloped-ceiling trim are copied unchanged from the tested `vancouver-view-corridor-massing` implementation; `rotate_polygon` (verified to preserve area and centroid) parameterizes footprint orientation.
2. **Four evaluators** (`solar.py`, `carbon.py`, `wind.py`) plus `evaluate.py`, combining them with corridor/zoning yield into one `evaluate_design()` call, the single source of truth every study, the MCP server, and the orchestrator all use.
3. **MCP server** (`mcp_server.py`): wraps `generate_massing`, `evaluate_design`, and `compare_structural_materials` as real MCP tools via the official Anthropic MCP Python SDK.
4. **Multi-agent orchestrator** (`orchestrator.py`): five Claude agents, tool-use-driven, sharing one live MCP session.
5. **NSGA-II** (`nsga2.py`) and **hypervolume** (`hypervolume.py`): a real evolutionary multi-objective search and its standard performance metric, both independently verified before use.
6. **Four hypothesis-testing studies** (`material_dominance_study.py`, `orientation_yield_theory.py`, `pareto_structure_analysis.py`, `search_comparison_study.py`): each states what it is testing, computes a real answer, and reports it plainly, including the one result (H1, strict form) that came back negative.
7. **Rhino output** (`generate_output.py`, `preview_render.py`, `grasshopper_component.py`): a real, structurally verified `.3dm`, a matplotlib preview, and a Grasshopper-native version of the same tested geometry.

## What's tested, and what isn't

`test_physics.py` (22 checks), `test_hypervolume.py` (6 checks, including an exact 2D case and a Monte Carlo convergence check), and `test_nsga2.py` (13 checks: correct non-dominated sorting and crowding distance against hand-built cases, an elitist archive that correctly rejects dominated candidates and evicts newly-dominated ones, and a small real integration run against `evaluate_design`) all independently verify the deterministic and search machinery before any study script relies on it. `test_mcp_server.py` verifies the real MCP server over the SDK's own in-memory client/server test transport (9 checks). `test_orchestrator.py` spawns the real server as a subprocess, the same transport a real MCP client uses, and drives the complete five-agent control flow with a scripted stand-in for Claude (8 checks), including one agent calling a real MCP tool mid-turn. Running this subprocess transport for real is also what caught and fixed a genuine bug: a stray `print()` in `viewcone_data.py`'s network-fallback path was polluting the MCP stdio channel until redirected to stderr, a failure the faster in-memory transport alone could not have caught.

The four hypothesis-testing study scripts (`material_dominance_study.py`, `orientation_yield_theory.py`, `pareto_structure_analysis.py`, `search_comparison_study.py`) are themselves the verification: each runs real, deterministic computation (1,080+ evaluations for the reference grid alone) and reports its actual result, including H1's partial falsification, rather than a result chosen in advance.

`orchestrator.py`'s live, un-scripted multi-round run (`python orchestrator.py`) requires `ANTHROPIC_API_KEY` and was not executed in the environment this repository was authored in, no key was available there. It is written against the documented Anthropic Messages API tool-use format and exercises the identical control-flow path `test_orchestrator.py` already verified end-to-end; only the actual content of Claude's proposals and critiques is unverified, flagged honestly rather than presented as a completed live run, the same standard applied to `vancouver-view-corridor-massing`'s `ai_directed_recommendation.py`. `grasshopper_component.py`'s `extrude_polygon_brep` calls `Rhino.Geometry.Extrusion.Create`, available only inside actual Rhino; written against the documented signature and fed the same tested trimmed-footprint data that produced `environmental_massing.3dm`, but not itself executed.

## Run it locally

```
pip install rhino3dm matplotlib mcp anthropic
python test_physics.py && python test_hypervolume.py && python test_nsga2.py
python test_mcp_server.py && python test_orchestrator.py
python material_dominance_study.py
python orientation_yield_theory.py
python pareto_structure_analysis.py
python search_comparison_study.py
python generate_output.py && python preview_render.py
```

## Licence

MIT, for Roman Jahandideh's original code and documentation only. City of Vancouver data and regulatory content,
and third-party libraries, keep their own terms and attribution; see [LICENSE](LICENSE) for the full scope.
