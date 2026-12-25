# Sculta port map: what to take, what to change, in what order

2026-12-25. Source: Sculta v0.5.0, commit `9e02c2a` (Rust, GPL-3.0-or-later).
**[READ]** = seen in the source. **[INFER]** = my judgement. **[CHECKED]** = tried with `blood check` on a few lines. **[UNCHECKED]** = not tested or not found.
No Sculta build, test or binary was run, and nothing was compared with Blender.
Paths: `core/` = `crates/sculta-core/src/`, `lang/` = `crates/sculta-lang/src/`, `mcp/` = `crates/sculta-mcp/src/`. Line counts are non-test lines, comments included.

## Verdict

1. **Do not port Sculta line by line. Write our core fresh, port selected algorithms one function at a time, and carry over its tests.** Its core solves a different problem (named solid parts edited by a script), and much of its bulk is Rust-specific speed work that fits Blood badly. [INFER]
2. **The tests are worth as much as the code.** There are 1,113 Rust tests in 51,357 lines, many of them small shapes with known answers. Those carry over whatever language or design we use.
3. **Seven Sculta ideas are better than our draft**, and `CORE_DESIGN.md` should change (section 2). The main ones: tags and selectors for naming faces, checks on every commit, and content fingerprints.
4. **Our draft is better on five points:** handles, object transforms, open attributes, one operation registry, and crash recovery. Sculta has none of the first four in the form we need, and I found no journal replay.
5. **The spike needs only about 700 lines of Sculta as reference.** Booleans are the expensive part, at about 19,700 lines. Do not start them until the spike passes.
6. **Licensing works, with one catch.** At least eight Sculta functions say they follow named Blender source files. If we port those, the credit goes to Blender as well (section 4).

## 1. Architecture [READ]

**Mesh** (`core/mesh.rs:916-955`). A list of f64 points and a list of polygons, not a half-edge structure; edge adjacency is built on demand (`:694-701`). Each `Face` (`:615-628`) owns its vertex list, tags, lineage number, material id, one UV set and one colour set. The attributes are fixed: no custom ones, none on vertices or edges, no second UV set.

**Scene** (`core/scene.rs:354-388`). A sorted map from part **name** to a reference-counted mesh plus its cached measurements. The name is the handle: delete a part, make another with the same name, and old references silently point to the new one. **Moving a part rewrites its vertices** (`:3496`). Only instances (`:150-157`) share a mesh with a separate transform. There is no modifier stack or dependency graph. The script is the parametric record, and a cache keyed by content (`core/op_cache.rs`) avoids repeated work.

**Operations.** There is no registry. A core function is wrapped by a `Scene` method, then again by a hand-written parser and dispatcher (`lang/pipeline.rs`, 9,174 lines). Names, allowed arguments and limits sit in parallel tables (`:1013, 1179, 1284, 1444, 1583`).

**MCP** (`mcp/main.rs`, 1,228 lines). Four tools: `eval, inspect, tx, export` (`:248-316`). Unknown arguments are refused by name (`:669-692`). Results are text, not structured data. A size limit on the tool list is enforced in CI.

**History.** Snapshots (`core/scene.rs:2224-2445`) copy the map of names and share the meshes. Undo is capped at 64 steps, and I found no redo. Their docs call a snapshot O(1), but the code copies one entry per part. Sharing stops at the part: editing one face of a 1M-triangle part stores a whole new mesh.

**Errors.** Mostly text: `Result<_, String>` below and a small enum above (`core/scene.rs:38-55`). Failed scripts roll back. `lang/repair.rs` then tries fixes on a scratch copy and suggests only one it has verified, within a time limit (`lang/lib.rs:128-153`). A panic is caught at the MCP loop (`mcp/main.rs:1168`), but `with_transaction` (`core/scene.rs:2267`) has no cleanup on panic. A panic could therefore leave a half-applied scene. [INFER, not reproduced]

**Checks.** Every strict commit tests for empty, non-manifold, zero-volume, inverted, overlapping and self-intersecting results (`core/scene.rs:2448-2580`). "Ran out of budget to verify" counts as a failure, not a pass. **Determinism** is a stated goal with tests behind it, including byte-identical exports across runs and threads (`tests/fuzz_invariants.rs`). Equality across operating systems: [UNCHECKED].

**Booleans** (`core/boolean.rs:1-20`). Find crossing triangles, split them, classify inside or outside, weld, then repair. The method uses tolerances, not exact arithmetic. Results that needed a nudge are flagged, and strict sessions refuse to use them. **Dependencies:** serde, serde_json, thiserror and smallvec, plus an optional C JPEG encoder. No geometry library: booleans, BVH, triangulation, PNG and compression are all in-house.

## 2. Fit with CORE_DESIGN.md

### Take from Sculta and change our draft

| Idea | Where | Change to our draft |
|---|---|---|
| Face and edge **tags and selectors** ("top", "sides", "vertical") | `core/selector.rs` | Our draft has no way to say which face to extrude. Store tags as a face attribute and make selectors an argument type |
| **Checks on every commit**, and "could not verify" is an error | `core/scene.rs:2448` | Add to `run`. Set it **per object**: leaves, cloth and cards are open on purpose |
| **Fingerprints** that void old check results after any edit | `core/mesh.rs:960-1055, 1442` | Add per mesh; also gives us the undo hash test and a cache key |
| **Short results that report only what changed** | `core/scene.rs` observations | Make this the default reply of `run`, with the full data on request |
| **Suggested fixes that were actually tried** | `lang/repair.rs` | Add once `run` works. Never apply one silently |
| **"Your last render is out of date"** notices | `core/scene.rs:534-600` | Cheap; follows from our revision numbers |
| **A hard size budget for the tool list**, and scene units | `CONTRIBUTING.md`, `core/units.rs` | Add both as a check and a scene setting |

**Typed operations or scripts?** Use both on one registry: typed operations underneath, with `run` also accepting expressions and loops. [INFER] Sculta's own trial (`docs/PHASE2_LANGUAGE_ABLATION.md`, 48 attempts per language) reports first-try success of 39 for its Python-like language, 35 for a shorter invented one and 33 for Blender Python, using about 40% of the Blender Python tokens. It is self-reported and did not test typed JSON operations, so test that ourselves.

### Keep ours

- **Index + generation handles.** Keep names as labels.
- **Objects separate from meshes, with a transform and a dependency graph.** "Move 1 of 10,000" needs this.
- **Flat arrays with named attributes.** They suit Blood better than a small list inside each face, and allow a second UV set, weights and shape keys later.
- **One registry that produces the schema, help, checks and undo.** Sculta's parallel tables show the cost of not having one.
- **Replayable journal and supervisor.** Sculta's optional log (`mcp/main.rs:857-903`) records calls, but I found no replay. We need it more: a trapped error in Blood kills the process.

### Neither design is enough

- **Undo on big meshes.** Spike test 5 says an undo step on 1M triangles stores only what changed. Sharing whole meshes fails that for a one-face edit, and sharing whole attribute arrays only half solves it. Decide whether arrays are split into blocks, and state the byte limit in the test.
- **Sharing in Blood.** Blood's `Shared<T>` must be released by hand, and `std.BTreeMap` rejects it as a value [CHECKED]. Rather than copy Rust's `Arc` maps, keep immutable mesh versions in one store and refer to them by integer id. A snapshot is then a list of ids. [INFER, not built]

## 3. Module inventory

Difficulty is my estimate for a Blood version with the same behaviour: **L** small and direct, **M** needs redesign in places, **H** long or numerically delicate. No module in the table has a required geometry crate; "SV" means it uses the smallvec crate. Inline tests are in brackets.

| Module (`core/` unless noted) | Lines | What it does | Rust features to replace | Difficulty |
|---|---|---|---|---|
| `boolean.rs` + `boxes.rs` | 13,986 (66) | Union, cut, intersect | SV, unsafe, worker threads, panic catching | H |
| `render.rs` + `render/` | about 8,660 (25+) | CPU preview, PNG, labels | threads, unsafe, optional C | M/H |
| `ops.rs` | 6,976 (4) | Extrude, inset, bevel, subdivision, mirror, arrays, decimate | SV | M; bevel H |
| `export.rs` | 6,095 (12) | GLB, STL, OBJ, others | unsafe, serde_json | M |
| `mesh.rs` | 5,496 (37) | Mesh type, normals, weld, fingerprint | SV, some unsafe | redesign |
| `scene.rs` + `preview.rs` | 4,803 (22) | Parts, transactions, checks, summaries | `Arc`, threads | redesign |
| `uv.rs` + `uv_policy.rs` | 4,746 (5) | Unwrap and packing, small trained weights | threads, unsafe | H |
| `primitives.rs` | 4,280 (1) | Box to gears, sweeps, text | SV | L/M |
| `step_brep.rs`, `analytic.rs` | 4,966 (7) | Exact CAD surfaces, STEP | | H; not needed for games |
| `import.rs`, `convert.rs`, `formats/` | 12,656 (2+) | About 20 formats | serde_json | M |
| `bvh4.rs`, `spatial.rs` | 5,134 (22) | Ray, overlap and distance queries | unsafe | M |
| `bevel_pro.rs` | 2,697 | Clamped and profiled bevels | SV | H |
| `invariants.rs` | 1,940 (8) | Volume, area, closedness, lint | | M |
| `deform.rs`, `curves.rs` | 3,239 | Bend, twist, lattice, curves | | M; see section 4 |
| `simd.rs` | 1,614 (4) | 4-lane maths for three instruction sets | 230 uses of unsafe | L: `std.simd` has these lanes |
| `cdt.rs` | 999 (7) | Constrained triangulation | unsafe | M/H |
| `remesh.rs`, `sdf_blend.rs`, `repair.rs` | 2,402 | Voxel remesh, smooth blend, repair | | M |
| `selector.rs`, `op_cache.rs`, `math.rs`, `units.rs` | 1,138 | Selectors, cache, vectors | | L |
| Smaller `core/` modules | about 7,500 | Instancing, 2D sketches, features, fonts, sorting | | mixed |
| `lang/` | 11,785 | Script language, fix suggestions | `Result<_, String>` | M; do not port the parser |
| `mcp/` | 1,228 (25) | MCP server | panic catching | L; use our spike |
| `cad`, `print`, `fem`, `sheet` crates | 25,204 | CAD, 3D printing, stress, sheet metal | | skip |
| `cli`, `server`, `wasm` crates | 4,421 | Other front ends | | skip |

**Where the tests are.** Core has 578 (334 of them in separate files, 16,575 lines), lang 318, print 97, cad 42, cli 39, mcp 27, others 12. `uv.rs`, `ops.rs` and `primitives.rs` have few inline tests; most of their coverage is in `tests/issue_regressions.rs` (62), `kernel_tests.rs` (29) and `regression_fixes.rs` (31). A further 5,700 lines of TypeScript tests need their npm package.

### Rust features with no direct match in Blood 0.0.22

| Rust | Blood | Basis |
|---|---|---|
| `a + b` on vectors | Not possible; use functions. Every formula must be rewritten by hand | [CHECKED] |
| `u128` fingerprints | No such type; use two `u64` | [CHECKED] |
| `Arc` with copy-on-write | `Shared<T>`, released by hand, not storable in `BTreeMap` | [CHECKED] |
| Catching a panic | I found no equivalent; overflow and bad indices end the process | docs read |
| Wrapping hash arithmetic | Explicit `wrapping_*` functions | docs read |
| Closures kept in variables or fields | Not allowed; pass them as arguments | docs read |
| Traits and generics | Exist; traits must be pure. Sculta uses few traits, so low risk | docs read |
| `SmallVec` | I found no equivalent; flat arrays avoid the need | signatures searched |
| Sorted maps, stable sorts, f64 maths, SIMD, parallel loops | Present in `std` | signatures read; speed and accuracy [UNCHECKED] |
| f64 vectors, mesh, glTF, BVH packages | `pkg/math` is f32 only; the rest not found. Write our own | signatures searched |
| `unsafe` pointer tricks and worker pools | Drop them; start with plain loops, then measure | [INFER] |

## 4. Origins and notices

- **Sculta:** one GPL-3.0 `LICENSE`, stated as "or later" in the README. I saw no copyright line per file; `package.json` gives the author as `wrong-nebula`. **Keep:** the licence, plus a comment on each ported function such as `Derived from Sculta v0.5.0 (9e02c2a), crates/sculta-core/src/ops.rs, GPL-3.0-or-later`, with the date we changed it.
- **Blender.** These say they follow GPL-2.0-or-later Blender files. I saw no Blender copyright line beside them:
  - `mesh.rs:3777, 3813, 3854, 3907, 4132, 4262` name `MOD_weighted_normal.cc`, `MOD_normal_edit.cc`, `MOD_skin.cc`, `curve_deform.cc`, `mesh_symmetry_snap_exec` and `BMO_planar_faces_exec`.
  - `deform.rs:1579, 1634` name `MOD_simpledeform.cc` and `MOD_wave.cc`. `deform_simple` (`:1230`) says it matches Blender's maths without naming a file.
  - "Or later" lets us combine them with GPL-3.0-or-later. If we need one, work from the Blender file itself and keep Blender's notice, as our rules require. None is needed for the spike or stage 2. Other Blender-derived code may exist without saying so. I searched for Blender names, not for similar code.
- **fastlibjpeg** (`crates/sculta-core/vendor/`): MIT, "Copyright (c) 2026 fastlibjpeg contributors", C and assembly. Leave it out; if used, keep its licence text.
- **Hullyeah** (same organisation): `uv.rs` and `uv_policy.rs` say parts come from it. I did not check its licence. Check before porting UV code.
- **Trained numbers** in `uv_policy.rs`: the training data's origin is unknown to me. Start without them.
- **Published methods:** Zhou 2016 and Jacobson 2013 (booleans), MikkTSpace-style tangents, Surface Nets, MaxRects. Credit them. I found no copied code marked for these.
- **Text aimed at AI agents:** `AGENTS.md`, `llms.txt`, `SKILL.md` and the setup guide address agents, but what I saw is normal product documentation. A search for override-style wording in docs and code found nothing suspicious. I did not read every file.

## 5. Port order

Every stage is compared with Blender 5.2.2 on the same input: vertex, edge and face counts, bounds, volume, area and non-manifold edges. GLB splits vertices at sharp edges, so merge by position first. Do not compare vertex order. Where the topology can fairly differ, compare surface distance.

### Spike: about 700 Sculta lines as reference

| Part | Source | Port or write fresh? | Tests to carry over |
|---|---|---|---|
| Handles, scene, registry, journal | ideas in `scene.rs` | **Fresh.** Sculta has no equivalent | `mcp/main.rs:1868`: 250 random steps where a failure must change nothing. Best single test to copy; add handles and restart |
| Transactions, undo, revisions | `scene.rs:2224-2445` | **Fresh**, same rules | `checkpoint_rollback_latest_and_fifo_eviction`; `cache_invalidation_on_mutation_and_cow_rollback` |
| Mesh and measurements | `mesh.rs:2872-3020` (normal, triangulate), `:3251` (volume), `:1442` (fingerprint) | **Port the small functions**, new storage | `pinch_vertex_two_cubes_...`, `test_issue_183_concave_quad_...` |
| Closed and manifold checks | `invariants.rs:114-1467` | **Fresh and simpler**; most of the length is fast paths | `issue_819_...inverted_outer_shell`, `issue_829_pinched_vertex_...` |
| Box, cylinder, cone, sphere | `primitives.rs:48-405` | **Port**, about 360 lines | `icosphere_*` pattern: counts, radius, closed |
| Transform | none usable | **Fresh**: stored on the object | bounds and volume under scale and mirror |
| Extrude | `ops.rs:30-200` | **Port the outward case**, about 170 lines | `extrude_zero_distance_is_rejected`, `test_semantic_selectors_...` |
| Radial array | `ops.rs:4535-4615` | **Fresh**, as shared instances | instance count and placement |
| Delete | none usable | **Fresh** | stale handle must be refused |
| GLB export | `export.rs:770-1365, 1602-1930` as reference | **Fresh from the glTF spec** | `test_glb_yup_roundtrip_...`, `glb_is_scaled_to_metres_...`, byte-identical export |

Do not copy these behaviours:
- `make_box` returns an **empty mesh** for bad sizes, and segment counts are silently clamped. Return a typed error instead.
- A negative extrude quietly calls the boolean code (`ops.rs:203-275`). Return "not supported yet" until stage 3.
- Extrude duplicates vertices once per selected patch, so two faces touching at one corner may pinch. [INFER] Test this case early.

### Stage 2: useful modelling without booleans, roughly 2,700 lines

Selectors (`selector.rs`, 536), inset (`ops.rs:281` onward), mirror and linear array (`ops.rs:4430-4535`), torus and revolve (`primitives.rs:510` onward), instancing, short diff replies, preview images, and expressions in `run`. **Port** selectors, inset, torus and revolve; **write fresh** the rest.
- Tests: `inset_border_is_exactly_amount_wide_on_every_side`, `inset_that_cannot_fit_...`, `revolve_rejects_...`, `issue_795_scale_invariant_selectors...`.
- Blender: Inset Faces, Mirror, Array and Screw on the same profile. For images, compare silhouettes only.

### Stage 3: booleans, about 19,700 lines

`boolean.rs`, `boxes.rs`, `cdt.rs`, `bvh4.rs`, `simd.rs`.
- **Do not port the whole thing first.** Spend a short trial on three routes: calling the Manifold library from C, porting only the general path without fast paths, or a fresh version from the published method. Manifold's build, licence and Blood binding are [UNCHECKED]. Port `cdt.rs` and a plain BVH either way; later stages need both.
- Tests first, whichever route wins: `csg_localized.rs` (10), `box_boolean_fuzz.rs` (9), `adversarial_soundness.rs` (7), `fuzz_invariants.rs` (8), and the boolean cases in `issue_regressions.rs`.
- Blender: Boolean modifier, Exact and Manifold solvers. Compare volume, closedness and surface distance, since triangulation will differ.

### Stage 4: finishing for game assets, about 15,000 lines

| Part | Source | Advice |
|---|---|---|
| Subdivision | `ops.rs:3664-4266` | **Port**; the maths is standard. Blender should match closely with the same creases |
| Decimate | `ops.rs:4641` onward | **Port**, compare surface distance and triangle count |
| Bevel | `ops.rs:976-3660`, `bevel_pro.rs` | Hardest here. **Work from Blender's `bmesh_bevel`** (allowed by our rules, with credit), since Blender is the judge. Use Sculta's bevel tests |
| UV unwrap | `uv.rs` | **Port the solver only**, after checking Hullyeah's licence. Write a simple packer |
| GLB and OBJ import | `import.rs` | **Fresh** from the specs, with Sculta's hostile-file tests |

**Not available from Sculta at any stage:** rigging, skinning, animation, texture baking and full rendering. Its `ROADMAP.md` puts them out of scope. Our own must-have list includes most of these, so Sculta covers the modelling part of the goal only.

## 6. Not checked

- Whether Sculta's results are right: `05-sculta.md` covers the binary. A port copies bugs too, so each ported function still needs its own Blender check.
- Speed of any of this in Blood, including the cost of vector maths as function calls.
- Whether Sculta's tests pass: counts are of tests present. `uv.rs`, `import.rs`, `step_brep.rs` and `render.rs` were skimmed by structure, not read through.
