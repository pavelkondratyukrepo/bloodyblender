# BloodyBlender

An experiment: can AI agents build a 3D tool for AI agents, in [Blood](https://github.com/anomalyco/blood), a new programming language meant to be easy for agents to write?

**Status, 2026-12-25: research and planning. There is no usable 3D tool here yet.** The core has not been started.

## The idea

Blender is built around human hands: selections, modes, brushes, panels. Here AI is the main user. Every operation is a plain command that says exactly what it changed or what went wrong, and a person watches, points and approves.

## What we found so far

- **A full copy of Blender is not realistic,** even with AI writing it. Blender has roughly 3.5 million lines of its own code (our estimate), and proving a copy correct is harder than typing it. A smaller tool for game assets looks possible in stages.
- **Most of the AI-friendly ideas could be a Blender add-on.** A new application has to earn its place. For us, much of the reason is learning.
- **An MCP server in Blood works on Windows.** Our prototype passed all 47 of its checks, but it ran on top of someone else's demo, and one bug in a command takes the whole program down.
- **We are not first, and others are far ahead.** [blood-blender](https://github.com/lassejlv/blood-blender) is porting Blender itself to Blood, with an MCP server, for Linux and macOS, and reports half of its feature list done. [Sculta](https://github.com/wrong-nebula/sculta) offers AI-driven modelling in Rust; it did well in our tests, with some silent errors. [More projects](docs/reports/07-blood-projects.md).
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
| `docs/CORE_DESIGN.md` | Draft design and the first experiment, with pass/fail tests. Not built |
| `docs/FAIR_TEST.md` | Rules for comparing this with Blender and Sculta. Not run |
| `checks/` | Comparisons with real Blender 5.2.2, the Blood speed tests (in progress) and the Richmond Coliseum test scene |
| `spikes/` | Throwaway prototypes, kept as evidence |

## How it is made

Claude writes almost everything here, including the reports and this page; Pavel sets the direction. The rules we try to hold to: real Blender is the judge, whoever writes a feature does not approve it, and nothing reports success it did not achieve. Numbers marked as estimates are estimates. Most timings were taken on a busy PC, so treat them as rough.

If you want to take this further or take it over, you are welcome to.

## License

GPL-3.0-or-later. See `LICENSE`.

This is an independent project. It is not affiliated with or endorsed by the Blender Foundation or the makers of Blood.
