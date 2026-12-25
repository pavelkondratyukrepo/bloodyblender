# Plan (proposed 2026-12-25, waiting for Pavel)

## Recommendation
**Keep our own small core, and fill it with tested parts from blood-blender, one at a time.** Do not port Blender from zero, and do not fork blood-blender now.

| Option | For | Against |
|---|---|---|
| **Our core plus their parts (recommended)** | Small, fast to build, made for AI; reuses work that already matches Blender | We must adapt and check each part |
| Fork blood-blender | Far more features today | Full build not possible on this PC so far; about 476,000 lines nobody here knows; changes daily |
| Help blood-blender run on Windows | Useful to others; we already have a working patch without the window | Needs Pavel's OK to contact the author; not our design |
| Blender add-on with the same tools | Quickest useful result | Not Blood, so less to learn |

The second and third can still be chosen later: nothing here closes them off.

## What we know
- blood-blender: 17 of 22 modelling cases match Blender 5.2.2. The main session reran 11 of them with the same outcome. Decimate and voxel remesh do not match. (report 09)
- sculta-blood: its booleans had 0 wrong volumes in 4,485 random checks; its subdivision, solidify and bevel can be wrong without an error. (report 08)
- Our engine: no wrong extrude found in 3,381 comparisons, but saving had a critical fault. Fixed on a branch, not fully tested. (report 10)
- Blood: about as fast as C on three small tests, with one confirmed compiler bug that gives wrong answers. (report 04)

## Order of work
Each step is done only when it matches Blender on our own cases **and** a different agent has failed to break it.

1. **Finish the core.** Repair the problems from the review (report 11), run the full tests and `attack.py` on `engine-fixes`, then merge. Blocked by Microsoft Defender until Pavel decides.
2. **`look`:** pictures, so an AI can see its work. Start from Basalt's CPU renderer (MIT).
3. **Mesh data for real models:** normals, UVs and materials that survive every edit. Sculta loses UVs here, so this is where we can be better.
4. **Bring in operations** from blood-blender: inset, bevel, Subdivision Surface, exact booleans, solidify. Each gets harder cases than its own project used, including Suzanne and thin or touching parts.
5. **`.blend` and `.glb` files,** checked by opening them in Blender.
6. **Build the Richmond Coliseum** in our tool and compare it with the Blender version.
7. **The fair test** in `docs/FAIR_TEST.md`: Blender MCP, Blender with our tools as an add-on, our tool, and Sculta or blood-blender.
8. Later: a window (bgpu), rigs, baking.

**Stop and rethink** if a borrowed part cannot be made to match Blender after three real attempts, if a Blood update breaks more than a day's work, or if the fair test shows no advantage over Blender MCP with typed tools.

## Side project
A small local model that repairs Blood errors: `fixer/README.md`. It must not delay the steps above.
