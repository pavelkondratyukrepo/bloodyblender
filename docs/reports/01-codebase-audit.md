# Audit: can blender-blood carry a full, AI-driven Blender?

2026-12-25. Commit `ac16571` plus the uncommitted Windows port, using the existing `blender-blood.exe`. Output was checked with Blender 5.2.2.
**[RAN]** = I ran it and saw the result. **[READ]** = from the source only. Paths are relative to `blender-blood/`.

## Verdict: start clean

The core has to be replaced whichever way we go: IDs, scene model, operations, evaluation, undo and `.blend` I/O. What would survive is the leaf code (path tracer, BVH, some mesh algorithms), and that is not enough to justify inheriting the rest.
The file formats are the clearest warning. All 7 `.blend` files I exported crash Blender 5.2.2, while the test suite reports the exporter as working.

**What argues for extending**
- The renderer works: the showcase scene renders convincingly on the CPU (glass, metal, procedural patterns). [RAN]
- Raw size is not a blocker: a generated 1M-triangle OBJ loads, builds a BVH and renders at 64x64 in 2.8 s, peaking at 710 MB. [RAN]
- The `.blend` container, compression and SDNA parsing handled files from 2.83 to 5.0; the mesh counts I compared matched Blender. [RAN]
- `BMesh` has real disk and radial cycles (`src/core/bmesh.blood:137-237`), and its tests check topology. [READ]

These show that Blood can do the work. They are not reasons to keep this code, which also has no license file, and `SPEC.md:10` says Blender's source was inspected to write it.

## The core, against a Blender-sized goal

| Part | What is there | Replace? |
|---|---|---|
| Object IDs | `ObjId` is an index into a `Vec` (`scene_types.blood:14,256`) with no generation counter. Delete only sets `visible = false` (`state.blood:1328-1333`), so real deletion would break every reference. No name lookup or uniqueness. | **Yes** |
| Scene model | One flat `Scene` of `Vec`s (`scene_types.blood:201`). Meshes can be shared, but shape keys and weights sit on the object. Collections are flat, with no instances. No custom properties, generic attributes, libraries or multiple scenes. Loops hold one UV set and no colours (`bmesh.blood:81`). | **Yes** |
| Evaluation | No dependency graph. One `dirty_scene` flag re-evaluates every object and rebuilds the whole BVH (`state.blood:365`). Modifiers re-run on a full mesh clone each time. Parent chains stop at 32, constraints at depth 8 (`scene_types.blood:1072-1080`). | **Yes** |
| Modifiers | A closed enum. Boolean embeds a copy of the other mesh; Shrinkwrap projects onto a sphere, not onto an object (`modifiers.blood:5-25,1311`). Neither can follow a live target. | **Yes** |
| Operations | No operator layer (next section). | **Yes** |
| Undo | Clones the whole `Scene`, up to 32 times (`state.blood:378`). About 250 MB per step for a 1M-triangle mesh, so up to about 8 GB (estimated from struct sizes, not measured). | **Yes** |
| Undo coverage | Grab/rotate/scale, material sliders, shape-key values, visibility and keyframes never push undo (`state.blood:891,1219,1238,1443-1476,1850`). [READ] | **Yes** |

## Can an AI call every operation and inspect the result without the GUI? No

- The only general action layer is `apply_action` with 84 `StudioMsg` variants (`state.blood:150,970`). It depends on selection, active tool and pixel positions, and returns nothing: failures are a silent `return` or a status string.
- The CLI has 8 commands and none edits a scene. `inspect` prints names and counts only, as plain text, for `.blend` only.
- Scripting offers 9 primitives, `light_add`, `modifier_add`, `shade_smooth`, `frame_set` and new materials (`scripting.blood:951-1171`). It always starts from an empty scene, so it cannot open or edit a file (`cli.blood`, `run_script_cmd`).
- Extrude, inset, delete-face and box unwrap exist only behind the UI. Loop cut, bisect, bridge, fill hole, dissolve and proportional edit are called **only by tests**, though the README lists several as features. [READ, by searching callers]
- `vse render` always renders a built-in demo timeline (`cli.blood`, `run_vse_render_cmd`).

## File formats: what is lost

### Export to `.blend`: unusable, and dangerous to real files
- [RAN] All 5 fixture round trips plus the `default` and `parity` scenes crash Blender 5.2.2 with an access violation on open. The `default` scene also crashes it through `libraries.load`.
- Likely cause: the writer invents its own 21-struct SDNA with made-up layouts (e.g. `ID` is only `name[66]`) and labels it Blender 4.5 (`blend_write.blood:60-200,310`).
- [RAN] Lost even when the app re-reads its own file:

| Fixture | Lost |
|---|---|
| cloth_brushes_demo | 24 shader nodes, 1 packed image, 16 curves/texts, 20 modifiers, all UVs |
| curve_bevel_profile | 54 shader nodes, 3 curves, 4 of 5 modifiers, all UVs |
| compound_collision_chain | 7 shader nodes, all UVs |
| color_vortex | 47 shader nodes |
| custom_lighting_nodes | 69 shader nodes, 1 modifier |

- The writer also has no code for parents, collections, visibility, armatures, weights, shape keys or constraints, so "deleted" objects come back. [READ]
- `convert x.blend -o x.blend` would overwrite the original with no backup or warning. [READ, not tried]

### Import from `.blend`: silently wrong for current files
- [RAN] **Meshes swap geometry.** In 5.2.2 files, different meshes store their attribute blocks (positions, UVs) under the same addresses, confirmed by dumping the blocks. The importer keeps one address map for the whole file (`blend.blood:2297-2303`), so the last mesh wins. A 2 m cube saved beside a 10 m cube imports as 10 m. A cube saved beside a sphere loses all its faces. Exit code 0, no warning.
- [RAN] **Cameras and lights lose Euler rotation** in 5.x files and point straight down, including in the shipped `custom_lighting_nodes-demo` fixture. The Euler branch is skipped once the default quaternion is converted (`blend.blood:2438-2449`).
- [RAN] Materials: a mirror (metallic 1, roughness 0) arrives as metallic 0, roughness 0.4. The code calls its method a "heuristic" (`blend.blood:1079`).
- [RAN] Rotation animation is ignored; location works. Only `location` and `scale` curves are evaluated (`scene_types.blood:962-971`).
- [RAN] Viewport/render-hidden objects arrive visible, and per-face materials collapse to the first slot. Newer meshes are forced to slot 0 and smooth shading (`blend.blood:1493`).
- [READ] Only 5 modifier types import; the rest are skipped without a message (`blend.blood:1626-1650`).

### glTF and FBX, checked in Blender 5.2.2 [RAN]

| | GLB | FBX (ASCII only) |
|---|---|---|
| Geometry, UVs | Kept; triangulated | Kept, but **100x too small** (no unit scale, `fbx.blood:487-494`) |
| Normals | Written; not compared | Not written |
| Materials | Colour, metallic, roughness kept; **glass becomes opaque** | Colour only |
| Lights, cameras | Kept | **Become empties** |
| Skins | Armature and vertex groups arrive; deformation not compared | Lost |
| Animation | Kept from glTF input; **lost from `.blend` input** (4 actions became 0) | Lost |
| Curves, loose geometry | Dropped silently (468 objects became 48) | Arrive as empties or empty meshes |

- `.gltf` output does not open at all: the buffer has no `uri` (`gltf.blood:2005`).
- glTF import ignores the format's defaults: Blender's gold (metallic 1, omitted as the default) imports as metallic 0.
- FBX import rejects Blender's own binary FBX ("malformed UTF-8 input"). Blender's older FBX importer rejects ours as ASCII.

## Lessons by subsystem

| Subsystem | Right idea | What went wrong | Check that would have caught it |
|---|---|---|---|
| Scene/IDs | Typed handles | Handle is an array index; delete means hide | Random create/delete/undo runs: old handles must fail cleanly, others must still resolve |
| Mesh kernel | Real half-edge structure | Good operations that nothing calls | Each public operation is reachable from the API, or CI fails |
| Modifiers | One ordered stack | Simplified versions under Blender's names | Compare with Blender on shared inputs: volume, bounds, surface distance |
| Evaluation | One evaluate entry point | Everything rebuilt on any change | Move 1 of 10,000 objects: assert evaluation count = 1 and a time limit |
| Undo | Simple and correct where used | Whole-scene copies; many edits skip it | For every operation: hash, do, undo, compare hash; cap memory per step |
| Operations | Central message reducer | Logic lives in the UI module and returns nothing | Run every operation headless; it must return a structured result or a typed error |
| CLI | Headless rendering | [RAN] `--samples abc --bogus --aov nonsense` exits 0; `bench --tris 1000000` runs 5,120 | Invalid-argument tests: unknown or unparsable input must exit non-zero |
| Scripting | Real CPython as an option | [RAN] Unknown modifier `DECIMATE` becomes Subsurf; `range(20000)` stops at 10,000; Python errors lose their message; Z-up scripts build Y-up | Run the same script in Blender and compare scene dumps; unknown names must raise |
| `.blend` read | Schema-driven parsing | Wrong data accepted without warning | Blender dumps each file to JSON; compare every field over many versions, with at least 2 different meshes per file |
| `.blend` write | None worth keeping | Tested only by its own reader | Every written file must open in real Blender and match the dump |
| glTF/FBX | GLB is a useful base | Losses never reported | Import into Blender and compare; exporter must return a list of what it dropped |
| Path tracer | Sound BVH and BSDF code | No reference images | Image comparison with Cycles on fixed scenes, with an error limit |
| GPU backends | Shared device switch | Vulkan shades diffuse only; tests accept any backend name | Same scene on CPU and GPU within an error limit; a skipped test counts as skipped, not passed |
| Physics, fluid, VSE, grease pencil, 3D text | Fine as sketches | Built for demos: cloth collides only with an object named `ClothSphere` (`scene_types.blood:997`), text is a 5x7 bitmap font | Reject literal scene names in core code; test on scenes the author did not write |
| UI editors | Headless UI tests | Node, graph and UV editors draw but have no edit messages [READ] | Each editor must complete one edit that changes the saved file |

## Swarm failure patterns, and the test suite

1. **Self-confirming round trips.** `.blend`, GLB and FBX exports are read back only by the app's own importer (`blend_tests.blood:130`, `io_tests.blood:335,698`). None opens Blender. The `.blend` test compares object, mesh and material counts, so lost UVs and nodes pass.
2. **Loose assertions.** The fixture with 468 objects is checked with `>= 5`; the one with 44, with `>= 10` (`blend_tests.blood`). Renders pass if enough pixels are not black (`metal_cycles_tests.blood`).
3. **Tests that cannot fail.** `backend == "vulkan" || "metal" || "cpu"` accepts every answer (`render_tests.blood:534`). Export requests are tested by checking that a flag was set (`studio_tests.blood`).
4. **Skips counted as passes.** 9 of the 89 passing tests return early on Windows, as `CLAUDE.md` already notes.
5. **Claims that are not true.** The README's "real `.blend` file compatibility", "`.blend` writer" and Autodesk FBX.
6. **Duplicated logic that drifted.** Modifier creation exists three times with different defaults: bevel width 0.06 in the UI, 0.05 in both script engines.

Better tests do exist and are worth imitating: BVH against brute force, Euler characteristic of primitives, exact Catmull-Clark counts, analytic shape-key and constraint results.

## Gates for the new project

1. Real Blender is the judge for every format and every modelling result, never our own reader.
2. Nothing is dropped silently: import, export and operations return a list of warnings, and a test plants unsupported data to prove it.
3. Every operation has a schema, runs headless, returns a structured result and passes the do/undo hash check.
4. CI fails on public operations that nothing calls, and on README features without a named test.
5. Whoever writes a feature does not write its acceptance test. Test files come from Blender or from outside.
6. Never overwrite a file we cannot fully reproduce: write a new file, or refuse.

## Not checked

- Interactive Studio use, and actual undo time or memory; both need the GUI. The full test suite was not run, by instruction.
- Anything on macOS/Metal. OBJ, STL, PLY and USD were not compared with Blender.
- Quality of physics, fluid and sculpt results, and render accuracy against Cycles.
- The export crash was seen in Blender 5.2.2 only; other versions were not tried.
