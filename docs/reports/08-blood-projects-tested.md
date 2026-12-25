# Six Blood projects, built and run on our PC

2026-12-25. Windows 11, i7-9700K (limited to 4 cores), RTX 3080 Ti with driver 610.88, Blood 0.0.22. Blender 5.2.2 was the reference. We built from copies, left the originals unchanged and edited none of their source.

## Verdict

1. **Five of the six work here.** Retina builds, but we could not get a picture out of it.
2. **blood-earcut and bgpu are ready to use.** Every blood-earcut answer had the exact area. bgpu passed all but 1 of the GPU tests that ran, on both Vulkan and Direct3D 12.
3. **sculta-blood saves us real work, but take functions from it one at a time.** Its booleans gave no wrong volume in 4,485 random checks. Its subdivision, solidify and bevel-after-cut give **wrong shapes without any error**.
4. **bloodvh is correct but 32-bit.** Our positions are 64-bit, so it needs a local origin or a 64-bit version.

| Project | Decision | Builds | Its own tests | Numbers | Licence |
|---|---|---|---|---|---|
| sculta-blood `8a47541` | **Borrow parts** | yes, 45 s | 335 of 335 | 64-bit | GPL-3.0-or-later |
| blood-earcut `532005a` | **Use it** | yes | 37 of 37 | 64-bit inside; see below | MIT, plus its NOTICE |
| bgpu `7bcc2f3` | **Use it** when we start the viewport | yes, 1 to 4 min per program | Vulkan 423 passed, 1 failed; D3D12 323 passed, 1 failed | set by our shaders | MIT |
| bloodvh `c073007` | **Borrow parts** | yes | 47 of 47 | **32-bit** | MIT |
| retina `7ccb78f` | **Ideas only for now** | yes, after a package update | 190 of 190, run without the shaders | mostly 32-bit | MIT, plus notices |
| bloodmesh `f7e1288` | **Ideas only** | yes, 11 s | 30 of 30 | 64-bit | **none**: never copy code |

**Safety.** We searched all six for downloads, network use, deletions and text that tries to steer an AI, and found nothing suspicious. We did not read every file. Download scripts exist in bgpu and Retina; we did not run them. Retina writes a cache to the user's local app data folder unless `RETINA_CACHE_TUBERIAS=0` is set, which we did.

## sculta-blood

We ran 97 cases from `checks/sculta-eval/` through it and the original Sculta 0.5.0, then compared the models with `compare_glb.py` at a tolerance of 0.0001.

| Result | Cases |
|---|---|
| Same shape (the port also adds a material called "default") | 53 |
| Different shape | 11 |
| Both correctly refuse | 5 |
| Only the original builds it | 4 |
| Not tested: the case loads a file, which is broken on Windows | 24 |

**Where the port is better:** four booleans that Sculta 0.5.0 gets wrong. The port's volumes (6.1225, 3.8263, 4.7013, 1.7221) match Blender's exact solver.

**Where the port is wrong and reports success:**

| Operation | Port | Correct | Cause |
|---|---|---|---|
| `subsurf(3)` on an L shape | volume 3.6228 | 2.3527 (Sculta and Blender) | It splits the end faces into triangles first |
| `solidify(0.1)` on an L shape | 2.3582 | 2.2880 (Sculta and by hand) | not traced |
| `bevel(sharp)` after cutting a hole in a box | 3.000 | 2.987 (Sculta) | It bevels only the rims of the hole |

The other three bevel differences are two small ones (up to 0.02) and one that follows from the third row. `decimate_bracket` also starts from that bevel.

**Random booleans**, checked by volume arithmetic: 4,600 pairs, 4,485 checkable, **0 wrong**. The original had 1 wrong in the same pairs. Volume does not catch every fault, such as a bad face layout.

**Other limits**
- **Loading a file from a script never works on Windows:** `ERR: import escapes allowed directory: ico6.obj`. `src/lang/assets.blood` compares paths using `/`, but Windows returns `\`. Absolute paths fail with `Invalid input at 97`. The `inspect` and `convert` commands do read files.
- **Errors say only where, not what:** `Invalid input at 1`. Sculta names the line and suggests a fix.
- Meshes stop at 200,000 triangles. A 327,680-triangle file gives `Invalid input at 1`.
- `a if c else b` inside a list comprehension is refused (3 of the 4 cases). The same shapes work when written out. The fourth is a cut with a tilt of 0.00001 degrees on two axes.
- `convert --repair` refuses two broken files that Sculta repairs (a fin and duplicate faces).
- UV maps are lost after a boolean or decimate, in Sculta too. Packing fills less of the image than Blender's.
- Over the 64 cases both build, it took 1.4 s against 6.1 s for the original, start-up included. This is rough: the PC was shared.

**Is the code clean enough?** Yes: small files, short comments, notes naming the Sculta file, 64-bit positions. Three things need changing on the way in:
- Its mesh holds triangles only, with quads implied by order, so our polygon mesh needs an adapter.
- Many functions read script text directly (`bevel_call(mesh, source, at, …)`). Take the inner function.
- Failures return a bare position. We need named errors.

**Our port plan (report 06) against what exists here**

| Planned | In sculta-blood | Advice |
|---|---|---|
| Normals, triangulation, volume, area, closed check | yes | Take |
| Box, cylinder, cone, sphere, torus, pipe | yes | Take; they return an empty mesh for bad sizes, so check first |
| Extrude, inset, mirror, radial and linear arrays | yes | Take extrude and inset; arrays stay ours, as instances |
| Booleans | yes, 2,333 lines against about 14,000 in Rust | **Take: the biggest saving** |
| Revolve, loft, sweep, decimate, remesh, unwrap | yes | Later, after checks against Blender |
| Subdivision, solidify, bevel | yes, with the faults above | Port from Sculta or Blender instead |
| Handles, scene, undo, journal, registry | no | Ours |
| Content fingerprint, full constrained triangulation | not found | Port or write |

Report 06 lists Sculta functions derived from Blender files. The port does not repeat those credits, so check that list before taking any function.

## blood-earcut

20 awkward polygons (100 holes, touching holes, slivers, repeated points, a 400-point spiral) in four modes: **80 of 80 exact in area, with no overlaps or reversed triangles**. The check uses fractions, and we confirmed it catches a deliberately damaged answer.

- Call `triangulate_with`, which takes 64-bit coordinates. `triangulate`, `triangulate_3d` and `extrude` take 32-bit ones: 5 km from the origin, 8 of 33 points merged.
- Turn on `conforming`. Without it, points along a straight side can be left unused, which leaves cracks against neighbouring faces.

## bloodvh

1,500 rays and 1,500 closest points on each of four meshes, against brute force. On the same 32-bit input: **0 different answers**, largest error 0.0000003. With a model 10 km from the origin, compared with 64-bit input, 78 of 1,500 rays differ and errors reach about 1 mm. Good for picking in the window with a local origin. Not for modelling operations.

## bgpu

- Finds the RTX 3080 Ti through Vulkan, Direct3D 12 and OpenGL.
- The compute example is correct, and the offscreen cube is identical pixel for pixel, on Vulkan and D3D12. The ray-traced shadow example works on Vulkan and is skipped on D3D12.
- The one failure, on both: `forwarded_matrix_parameters_fragment … 1 of 4 values are wrong; the first is number 0, 2 and not 3`. It passes on Microsoft's software renderer. Avoid passing matrices between functions in fragment shaders until it is understood.
- 30 tests were skipped on Vulkan and 120 on D3D12.
- **Vulkan's tests first failed 424 times because of this PC, not bgpu:** an Epic Games overlay entry points to a missing file, and the test runner treats that message as an error. Setting `VK_IMPLICIT_LAYER_PATH` to an empty folder for that run fixed it. The examples ran without this.
- `blood pkg add` cannot install it, because it calls system libraries. It must be copied into our workspace with `allow_ffi: true`.

## Retina

- It is pinned to Blood 0.0.19. `blood pkg update` in our copy fixed `package.lock: image exceeds its package.blood edge: the ref pin`.
- It ships shaders as source and needs the Vulkan SDK to compile them. The SDK is not installed, so it stops with `NotFound, path: shaders/trazador.spv`.
- We tried the older shader compiler inside Blender. It produced invalid shaders (`ID '5023[%5023]' has not been defined`), and the NVIDIA driver crashed on them (`exception 0xc0000005` in `nvoglv64.dll`). **This does not show that Retina itself is faulty.**
- It has a command that renders a `.glb` (`cortos.carga`), which is what we want. The Richmond Coliseum was **not rendered**.
- Next step, if wanted: install the Vulkan SDK and Open Image Denoise 2.5, which are downloads needing Pavel's OK.

## bloodmesh: ideas worth having

- Every edit replies with a check: closed or not, open edges, separate shells, volume and bounds.
- A recipe is evaluated fully in memory and saved only if it works. A failed one leaves the file untouched.
- One preview image shows several named views.
- Errors are JSON with a fixed code, and MCP tools are marked read-only or destructive.

## Not tested

Windows and live viewports, bgpu's OpenGL tests, Retina's rendering, sculta-blood's web server and Blender export, its other file formats, meshes above 200,000 triangles, memory use, and any other GPU.

Scripts: `checks/blood-projects/` (`sculta_pair_run.py`, `sculta_pair_judge.py`, `sculta_cli_fuzz.py`, `geom_check.py`, `geom_probe/`).
