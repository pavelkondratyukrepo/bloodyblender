# 3D projects written in Blood

Searched 2026-12-25 through GitHub search, six community "awesome" lists and web search. Everything here was **read, not run**: features and results are the authors' own claims. Blood projects appear daily, so this list is incomplete.

## Main finding

**[blood-blender](https://github.com/lassejlv/blood-blender) is already doing what this project set out to do:** a port of Blender 5.3.1 to Blood with an MCP server, where a feature counts as done when it matches real Blender.

- GPL-3.0, Blood 0.0.22, for **Linux and macOS**. We found no Windows support.
- First commit 2026-12-24 11:11 UTC. About 21 hours later: about 2,040 commits and 29 MB of Blood code. One person plus an AI agent account.
- It claims 2,093 of 4,156 features (50.4%): strong on meshes, modifiers, armatures, animation and nodes; weak on files and assets, UV operators and the interface; nothing yet for add-ons, Python and the video editor.
- Its README says some finished calculations still have no operator, so "done" does not always mean usable.
- 2 stars, no forks. Not checked by us or, as far as we found, by anyone else.

**What this does to our scope report (02):** its view that verification is the hard part stands, but its cost and time estimates for writing the code look too pessimistic if these numbers hold up.

## Others close to ours

| Project | What it is | Licence | Platform noted | Use to us |
|---|---|---|---|---|
| [sculta-blood](https://github.com/yosalama/sculta-blood) | Sculta's command-line tool ported to Blood, 1.5 MB of code | GPL-3.0 | Tested on Linux | May already contain the ports our plan needs |
| [bloodmesh](https://github.com/yadieldanger/bloodmesh) | Parametric modelling, MCP server, native viewer | **none** | Windows | Ideas only: no licence, so no copying |
| [blood-3d](https://github.com/machillef/blood-3d) | Scene format, 18 commands over MCP and command line, Vulkan renderer | MIT | Linux | Interface ideas |
| [bob-blood](https://github.com/DECRUX9812/bob-blood) | Modelling and path tracing for agents | custom, not read | not checked | Look at the licence first |
| [feruscad](https://github.com/praveenperera/feruscad) | CAD for 3D printing, for agents | Apache-2.0 | not checked | Checks for closed, printable parts |

## Building blocks

| Project | What it is | Licence |
|---|---|---|
| [bloodvh](https://github.com/lassenordahl/bloodvh) | Ray casts, closest points and overlap tests on meshes | MIT |
| [blood-earcut](https://github.com/lassenordahl/blood-earcut) | Polygon triangulation with holes, and extrusion | MIT, with a NOTICE file |
| [bgpu](https://github.com/Joseluk/bgpu) | wgpu ported to Blood: Vulkan, Direct3D 12, Metal, OpenGL, with windows on Windows | MIT |
| [bbox3d](https://github.com/Joseluk/bbox3d) | Box3D physics ported; claims bit-identical results on Windows and Linux | MIT |

## Renderers and engines

- [Retina](https://github.com/BenGFly/retina): GPU path tracer with hardware ray tracing, made for agents that make films. MIT.
- [Basalt](https://github.com/osfv/basalt): CPU terrain renderer with a Windows viewer. MIT.
- [Bones](https://github.com/spacemandev-git/bones-games-engine): AI-driven game engine, native and web, about 4,600 commits. MIT.
- [Pulse](https://github.com/michidk/pulse): Vulkan game engine that agents drive from the command line. MIT.

## Options for us

1. **Test blood-blender with our own checks, and try to get it running on Windows.** Windows is the clearest gap, and we have already dealt with Blood on Windows.
2. **Keep our small engine** as a way to learn and to try ideas a port of Blender does not aim for: typed results, precise undo, crash recovery.
3. **Carry on as if we had not seen it.** Not recommended: we would be repeating work that is far ahead.
