# blood-blender, built and tested on Windows

Source: `lassejlv/blood-blender` at `536c3f4`, GPL-3.0, a port of Blender 5.3.1 for Linux and macOS. Tested on Windows 11 with Blood 0.0.22 against Blender 5.2.2. **[M]** measured here, **[C]** the project's claim, **[J]** our judgement.

## Verdict

- It runs on Windows without its window. A trimmed command-line and MCP build works after a small patch. [M]
- Most of the modelling we tried is exact: 17 of 22 cases match Blender within 0.00001. Four give another result and one is refused. [M]
- Its "done" score is measured honestly but on small, easy cases. Decimate and voxel remesh pass its checks here, yet differ from Blender on ordinary meshes. [M]
- The complete program was not built on this PC, because memory ran out both times. [M]
- **Recommendation [J]:** do not start over and do not fork the whole thing now. Take its tested mesh, modifier, boolean and .blend packages one at a time, check each against Blender ourselves, and offer the Windows changes back only after a separate decision.

## Does it build on Windows?

| What | Result [M] |
|---|---|
| Fetching packages, generating the registry | Works, 2,079 operators, modifiers and nodes |
| `blood check`, all packages | Passes with our final patch and the full registry: 247 s, 4.4 GB |
| Full registry, command line only, development build | Stopped by our limit at 7.6 GB after 371 s |
| The same, retried once with 19.9 GB free | Stopped after 35 s at 1.4 GB, because other programs took the memory. This says nothing about what the build needs |
| Trimmed: modelling, modifiers, UV, .blend | Builds in 168 s, 6.3 GB, 31 MB program |
| Trimmed: rendering, modifiers, file formats | Builds, 41 MB program. First tries stopped at 6.2 GB; the last took 103 s and 3.6 GB, probably reusing earlier work |
| Trimmed: physics, sculpting, nodes, compositor, panels | Builds in 257 s, 8.5 GB |

The project's CI notes say the app needs 15 to 18 GB and add 16 GB of swap [C]. Other work was running on the PC, and the limit we hit was usually memory Windows would still promise (RAM plus page file), not RAM alone. One compiler process does nearly all of it, so fewer jobs should not help much [J]. A build with almost no operators and no 3D view had already reached 6.2 GB when it was stopped, so much of the cost is in the shared core [J].

Every working build here leaves out most operators, the 3D view, the window, video and EEVEE.

## The Windows gap

`checks/blood-blender/windows.patch` holds every change. It applies cleanly to the original files.

| Part | Added | Removed |
|---|---|---|
| Windows: link sections, drive letters, `.exe`, FFmpeg loading | 40 | 14 |
| Windows: a program without a window (`tools/headless`) | 156 | 0 |
| Only to save memory: MCP `look` without the 3D view | 3 | 215 |

What is still missing:

- **Window.** Its UI package is an adapted copy of Blood's own, and the Windows files were left out. Blood's originals exist under MIT but must be fitted to the changed interface. This is the largest piece, probably days rather than hours [J].
- **3D view and EEVEE.** They need wgpu-native 29.0.1.1 for Windows (from the gfx-rs/wgpu-native releases; size not checked, not downloaded). Without it the code says there is no GPU.
- **Video.** Needs FFmpeg libraries. Our loading code compiles but was never run.
- **Live sharing between window and agent.** Uses Unix sockets and Linux tools; it passes the check but was not run.

## Do results match Blender?

Same steps in both programs, then Blender 5.2.2 opened the port's .blend and compared vertices, edges, faces and UVs. All 21 files the port saved opened in Blender. [M]

| Case | Result |
|---|---|
| Primitives (9), extrude region and individual | Match |
| Bevel edges, vertices and modifier; inset both ways | Match |
| Subdivide smooth, Subdivision Surface, Solidify, Array with merge | Match |
| Booleans: exact difference, coplanar union, manifold intersect | Match, two with another vertex order |
| Bisect with fill; triangulate then limited dissolve | Match (UVs not compared for the last) |
| UV unwrap with seams | Differs: same island shapes, placed differently |
| Smart UV Project on Suzanne | Differs: other islands |
| Decimate to 40% on Suzanne | Differs: 200 faces, Blender 300 |
| Voxel remesh on Suzanne | Differs: 2,331 faces, Blender 1,606 |
| Mirror with bisect | Refused with a clear error; the source says it is not written |

We looked further into the four differences with 32 more runs:

- **Decimate** differs on every mesh tried. On a triangle sphere the shape is right and the UVs are off; on meshes with quads the face counts are wrong too.
- **Voxel remesh** matches on plain spheres at coarse sizes and differs on Suzanne at every size.
- **Smart UV Project** matches on a cone and differs on a sphere, torus and Suzanne. Cube projection matches.

**Version difference?** Not settled, because Blender 5.3.1 was not downloaded. For decimate and remesh it is unlikely [J]: the project's own small cases for both pass against 5.2.2 as well, so the two Blender versions agree there. For UV unwrapping and packing it is quite possible.

## How far to trust its score

The README claims 2,093 of 4,156 features done [C]. The method is good [J]: the same cases run in real Blender and in the port, a case must change something, and a 1% error must be noticed. We ran it against 5.2.2 [M]:

| Package | Done | Failing |
|---|---|---|
| mesh_edit | 47 | 2: an operator 5.2.2 does not have, and triangles to quads (2 of 7 cases) |
| modifiers | 38 | 5: Boolean (4 of 18 cases) and four Skin features |
| uv_edit, 5 of its 54 checks | 2 | 3: pack islands (15 of 64 cases), unwrap (7 of 60), Smart UV Project (3 of 40) |

The weak spot is the choice of cases. Decimate by collapse is only tried on a cube at 83% and a small sphere at 99% or more. Remesh is only tried on a cube, cylinder and sphere. The Clay Strips brush is tried with two dabs. The failures in the table may come from the version difference or from Windows; we could not tell.

**Can "done" features be used?** By reading the registry, of 1,966 checked operators, nodes and modifiers, 1,964 are registered for the command line and MCP. From a random sample of 15 checked features:

- 6 did their job on a small scene: screw, Cast, hook to new object, boid rule, Clay Strips, switch curve direction.
- 3 nodes could be added to a tree and 1 render setting could be set; we did not check their effect.
- 3 ran without error but our scene gave them little to act on: select similar bones, NLA select all, clear filter.
- 1 needs a UV editor window and says so (UV box select).
- 1 could not be judged, because our trimmed build lacked the Geometry Nodes package (new Geometry Nodes modifier).

## Using it as an agent

Measured with `mcp_session.py`:

- Starts in 0.02 s. 8 tools, 5 KB of descriptions: find, describe, run, scene, read, check, look, history. Operators are looked up on demand instead of listed. This is a design worth copying [J].
- Built a table with a bevel, four legs and an image texture in a few calls. Most calls took under 0.01 s. Several steps can go in one call and are kept or dropped together.
- Rendered it on the CPU: 640 x 400 with 16 samples in 19 s, 1920 x 1080 in 42 s. The picture was right.
- Undo and redo restored the scene, by named step.
- About 17 bad inputs (wrong names, types, huge numbers, broken files, bad JSON) all gave clear errors, often with the nearest valid name. Nothing crashed.
- Running 1,112 different operators with default settings on the default cube, across four builds, gave no crash, no hang and no broken mesh. Many simply refuse because the scene does not suit them.
- Slips: Unicode names such as `BézierCurve` must be typed exactly, and Clay Strips with default settings changes nothing.

## Code quality

- 2,380 Blood files: about 476,000 lines of code, 37,000 of tests, 12,600 of number tables [M]. Some large files counted as code are data, such as color tables and fonts.
- The parts we read are clear, name the Blender file they come from, and refuse what is not ported [J].
- Some work is done twice: decimate exists separately in the modifier and in the mesh operator [M].
- The C files we read held nothing suspicious. About half of the GPU file was not read; it is compiled out here.

## What to do with it [J]

1. **Take parts first.** Best candidates: exact booleans, bevel, inset, extrude, Subdivision Surface and .blend writing. GPL-3.0 fits our license; credit the commit and keep its notices.
2. **Copy the ideas:** the 8-tool MCP design and scoring against real Blender, with harder cases of our own.
3. **Contribute** the Windows patch and the mismatches above, only once contacting the author is approved.
4. **Do not fork the whole program yet.** A build that needs this much memory makes every change slow on this PC.

## Not tested

- The full program, window, 3D view, EEVEE, video, live mode, animation playback, Python and add-ons.
- Blender 5.3.1 itself, so version differences stay open.
- Rendered pictures were looked at, not compared with Blender's.
- Whether the sampled nodes compute the right values; we only added them to a node tree.
- Most of the 2,093 claimed features. Scoring all of uv_edit gave no result in 11 minutes on Blender's side, so we stopped it.

Scripts and cases: `checks/blood-blender/`.
