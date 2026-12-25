# BloodyBlender

An experiment: can AI agents build a 3D tool for AI agents, in [Blood](https://github.com/anomalyco/blood), a new programming language meant to be easy for agents to write?

**Status, 2026-12-25: a first experiment. There is no usable 3D tool here yet.** A small engine can build and edit simple shapes over MCP, but it cannot make pictures, materials, bevels or cut-outs. An independent test found a fault that can make a saved project impossible to open, so do not keep work in it. Fixes are written but not fully tested.

## The idea

Blender is built around human hands: selections, modes, brushes, panels. Here AI is the main user. Every operation is a plain command that says exactly what it changed or what went wrong, and a person watches, points and approves.

## What we found so far

- **A full copy of Blender is not realistic,** even with AI writing it. Blender has roughly 3.5 million lines of its own code (our estimate), and proving a copy correct is harder than typing it. A smaller tool for game assets looks possible in stages.
- **Most of the AI-friendly ideas could be a Blender add-on.** A new application has to earn its place. For us, much of the reason is learning.
- **An MCP server in Blood works on Windows.** Our prototype passed all 47 of its checks, but it ran on top of someone else's demo, and one bug in a command takes the whole program down.
- **We are not first, and others are far ahead.** [blood-blender](https://github.com/lassejlv/blood-blender) is porting Blender itself to Blood, with an MCP server, for Linux and macOS, and reports half of its feature list done. [Sculta](https://github.com/wrong-nebula/sculta) offers AI-driven modelling in Rust; it did well in our tests, with some silent errors. [More projects](docs/reports/07-blood-projects.md).
- **blood-blender's modelling is good.** Without its window, it ran on Windows after a small patch. 17 of 22 modelling cases matched Blender 5.2.2; decimate and voxel remesh did not. We could not build the whole program on our PC. [Report](docs/reports/09-blood-blender-tested.md).
- **Our small engine held up on geometry and failed on saving.** No wrong extrude was found in 3,381 comparisons with Blender, but there were 10 other faults, and our own tests had missed them. [Report](docs/reports/10-engine-attack.md).
- **Blood is fast but very new.** On three small tests it used about as much processor time as C. It says it will break compatibility before 1.0, and we confirmed a compiler bug that gives a wrong answer without a warning.

## The test scene

![Richmond Coliseum, rendered in Blender](checks/scenes/richmond-coliseum/reference/street_hero.png)

**Real Blender made this picture, not our tool.** It is the Richmond Coliseum in Virginia, built by a script. Our tool has to reproduce it, step by step. The plan comes from OpenStreetMap; the heights are estimated from photos. [Details and known differences](checks/scenes/richmond-coliseum/README.md).

Site geometry: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright).

## What is here

| Path | Contents |
|---|---|
| `docs/STATUS.md` | Current state, decisions and next steps. Start here |
| `docs/reports/` | The research, including what could not be checked |
| `docs/PLAN.md` | Proposed next steps, not agreed yet |
| `docs/CORE_DESIGN.md` | The design and its first experiment, with pass/fail tests |
| `engine/` | The first version of our engine. Not for real work |
| `fixer/` | Side experiment: a small local AI model that repairs Blood errors |
| `docs/FAIR_TEST.md` | Rules for comparing this with Blender and Sculta. Not run |
| `checks/` | Comparisons with real Blender 5.2.2, the Blood speed tests (in progress) and the Richmond Coliseum test scene |
| `spikes/` | Throwaway prototypes, kept as evidence |

## How it is made

Claude writes almost everything here, including the reports and this page; Pavel sets the direction. The rules we try to hold to: real Blender is the judge, whoever writes a feature does not approve it, and nothing reports success it did not achieve. Numbers marked as estimates are estimates. Most timings were taken on a busy PC, so treat them as rough.

If you want to take this further or take it over, you are welcome to.

## License

GPL-3.0-or-later. See `LICENSE`.

This is an independent project. It is not affiliated with or endorsed by the Blender Foundation or the makers of Blood.
