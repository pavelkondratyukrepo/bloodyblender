# Sculta 0.5.0: how good is it, and what should we do with it?

Tested 2026-12-25 on Windows 11, using the official `sculta-windows-x86_64.zip`. The judge was Blender 5.2.2.
**[M]** = measured here, **[R]** = read in Sculta's docs, source or issues, **[J]** = my judgement.

## Verdict
1. **Sculta is good.** Its interface suits AI agents very well, and its mesh results mostly match Blender. [M]
2. **Connect to it and learn from it. Do not fork it as our base now.** Use it as a separate program next to our tool, as a contestant in the fair test, and as a second judge beside Blender. [J]
3. **It is a modelling tool, not yet a game-asset pipeline.** Editing a textured model drops its UVs and textures without a warning. Normal maps, rigs and animation do not survive, FBX import loses UVs and textures, and FBX export needs Blender. [M]
4. **Strict mode is not proof of a correct result.** In 5,353 random boolean pairs it reported success with a wrong volume 3 times. Any pipeline using it needs its own checks. [M]
5. **For Blood:** Sculta already covers most of our planned mesh milestone. Starting from zero makes sense for owning the code and learning, not because modelling by AI is unsolved. The open ground is textured editing, rigs, baking and engine-ready checks. [J]

## 1. Safety and network
- The docs I read describe no telemetry or auto-update. The only network code is a separate, opt-in `sculta-server`. [R]
- Neither program imports a Windows networking library, and the MCP server had 0 TCP and 0 UDP endpoints when checked after a session. [M] This was one check, not continuous monitoring.
- File access is **unrestricted by default**. With `--root DIR`, all three attempts to read or write outside the folder were refused. [M]
- `.fbx` and `.blend` export start a local Blender. [R, FBX confirmed M]

## 2. Interface
**CLI:** `eval`, `lint`, `render`, `draw`, `inspect`, `convert`, `ledger`, `spec`, `doctor`, `version`, `help`. Exit code 3 means a geometry check failed. [M]
**MCP:** four tools, about 4 KB of schema in total. [M]

| Tool | Arguments | Purpose |
|---|---|---|
| `eval` | `code` (required), `strict`, `out[]`, `part`, `scene`, `size`, `view`, `mode`, `inline` | Run a script; export and preview in the same call |
| `inspect` | `part`, `lint`, `topic` | Scene state, one part's features, checks and contacts, or extra documentation |
| `tx` | `action` (checkpoint, rollback, undo, reset), `tag` | History |
| `export` | `path`, `paths[]`, `part`, `scene`, `size`, `view`, `mode`, `inline` | Files and previews |

**How four tools cover many operations:** the operations live in a small language, not in the schema. `box(4,2,1) | bevel(top_rim,0.1) | cut(cyl(0.3,2))` is one call. The core language fits in the `eval` description, and rarer operations are fetched by topic.

What works well [M]:
- **Errors:** they name the line, list valid options and often give a corrected line. `bevl` returned `did you mean 'bevel'?` plus the fixed script. Python-style loops and method chaining got specific advice.
- **All or nothing:** a script that failed on line 2 left nothing from line 1 behind. Undo, checkpoints and rollback all worked.
- **Scene answers:** every edit returns size, volume, topology and what changed. It can also report planes, wall thickness, contacts and clearances, and scripts can `assert` them.
- **Previews:** a 512 px image rendered in about 2 ms and came back inline. It is a CAD-style view, not a material preview.

Weak points [M]: edges are chosen by name (`top_rim`, `sharp`), which limits free-form editing, and the setting that raises the size limit is missing from `help`, the `limits` topic and the error message.

## 3. Quality against Blender
I ran 92 planned cases; 53 had a Blender version of the same operation on the same input. [M]
- 76 succeeded in strict mode; 3 of those were wrong or lost data (B2, B3 below).
- 4 were refused with a clear reason: self-crossing outline, self-crossing tube, `extrude(sides)`, and cutting a shape by itself. 12 broken-input cases were refused with the fault named.

| Area | Result | Notes |
|---|---|---|
| Primitives (9) | Pass | Volumes match Blender or the formula where there was one |
| Extrude, inset | Pass | `extrude(sides)` is **unsupported** |
| Bevel (10) | 9 pass, 1 fail | Cube and concave L match Blender with 1 segment. Too-wide bevels are clamped with a warning. After a boolean, Sculta's bevel was clean where Blender's had 8 self-intersections |
| Boolean (20) | Pass | Includes shared faces, identical solids, 1e-7 offsets and near-parallel faces |
| Array, radial, mirror, negative scale | Pass | Touching copies are merged properly |
| Subdivision, remesh, bisect, shell, solidify, twist | Pass | Subdivision matches Blender with its limit-surface option off |
| Decimate | Pass on shape | Same triangle counts as Blender and a surface within 0.3% of model size. UVs are lost (B2) |
| UV unwrap (5) | Pass | No flipped triangles, and tighter packing than Blender's Smart UV on 3 of 5. The noisy shape had 0.2% overlap against Blender's 0 |
| Broken input (7 meshes) | Pass | `repair()` fixed 5 of 7. It refused two cubes sharing an edge and overlapping shells |

**Random booleans:** 5,353 pairs, four operations each, checked by volume arithmetic. 3 pairs were silently wrong (0.06%) and 3 had a false refusal. On the same first 600 pairs, Sculta had 1 wrong volume; Blender's Exact and Manifold solvers had none. Blender's Exact solver did return open or non-manifold edges on 13 of those 600.

### Bugs: reports success, result is wrong
**B1. Boolean adds volume.** The cut result is larger than the original:
```text
a = cone(1.0,1.0,2.0,segs=16) | rot(0,0,45) | move(-0.75,-0.25,-0.25)
b = box(1.25,0.5,0.5) | rot(0,0,45) | move(0.5,-0.75,-0.25)
r = a | cut(b)        # a = 6.1229, r = 6.2421, Blender = 6.1225
```
A related bug is already public as [issue 928](https://github.com/wrong-nebula/sculta/issues/928). I reproduced it: two parts 120 mm wide join into one 163 mm wide, reported `OK`.

**B2. UVs vanish without a warning** after `cut`, `bevel` or `decimate`; textures go with them on an imported model.
```text
r = box(2,2,2) | unwrap() | cut(cyl(0.5,3))        # exported GLB has no TEXCOORD_0
r = icosphere(1,4) | unwrap() | decimate(ratio=0.3)  # same
```
Unwrapping last works for new models but cannot save an existing texture layout, so textured LODs are not possible this way.

**B3. Bevel too narrow on sharp corners.** `extrude2d([(0,0),(4,0),(4,1)],0,2) | bevel(top_rim,0.1)` has a 14 degree corner. In a sweep, corners of 30 degrees and up got the full 0.1; a 20 degree corner got 0.017, with no warning.

**B4. FBX size.** `load("model.fbx")` in a metre scene gave a 4.9 m Blender export a size of 491 m, with no warning. `sculta convert` handled the same file correctly.

### Losses on import and export
Test asset: two objects, UVs, colour textures, normal maps and a rotated, scaled parent.

| Path | Kept | Lost |
|---|---|---|
| GLB in and out | Shape, scale, UVs, colour textures, metal, roughness | Normal maps (**warned**) |
| Rigged GLB | Shape, UVs | Skeleton, animation, shape keys (**no warning**; docs say animation is not preserved) |
| FBX in | Shape, material names | UVs, textures, metal, roughness (**no warning**) |
| OBJ in | Shape | UVs and materials (**no warning**; the format table lists `vt`) |
| USDA in | Shape, scale | UVs and materials (**no warning**) |
| FBX out | Shape, UVs, colour textures | Works only through Blender |
| USD out | Shape, metal, roughness | UVs, textures (**no warning**) |

## 4. Speed
The PC was at 100% load from other work, so treat these as rough. Medians, with ranges.

| Task | Sculta | Blender |
|---|---|---|
| Start, small model, write GLB | 0.34 s (0.12-0.49, bracket) | 2.6 s (1.8-3.2, plain cube) |
| Same bracket in a running MCP session | 1 ms (1-137) | not tested |
| Load 1M triangles | 3.5 s (2.4-3.7) including start | 1.2 s (1.2-2.0) import only |
| Load and export 1M | 3.4 s (2.9-5.0) including start | 4.0-8.3 s, import plus export |
| Reduce 1M to 100k | 25 s (21-29) including start and load | 28 s (24-37) for the step alone |
| Cut a box from 1M | 6.1 s (5.5-6.8) including start and load | 7.2 s (4.8-9.7), Manifold solver, step alone |

Sculta wins clearly on startup and small edits; on large meshes the two are close. **By default Sculta refuses meshes over 200,000 faces or 32 MB.** The 1M test needed `SCULTA_MAX_FACES` and `SCULTA_MAX_IMPORT_BYTES`. The author's claims of 77-89x faster starts and 3.5x fewer AI tokens were not retested.

## 5. Project health
- **Activity [M]:** started 2 December, 754 commits, 9 releases, about 7.5 MB of Rust. 0.4.8 and 0.5.0 shipped on the same day. 46 contributors; one made 68% of the commits.
- **Issues [M]:** 326 in total, 35 open, median time to close 30 hours, from 117 different people.
- **Pull requests are disabled.** Changes go in as issues, which maintainers implement. [R] Building on Sculta therefore means a fork or waiting for them.
- **Tests [R]:** 108 Rust test files, about 20% of the Rust code, plus fuzzing and checks against other CAD tools. Of the 30 latest finished CI runs on `main`, 21 failed. [M]
- **Library use [R]:** Rust crates, JavaScript/WASM and HTTP. I found no plugin system. The Rust library can already carry UVs through booleans (issue 847), but the script language did not in my tests.
- **Is the star count matched by real use?** Partly. Use is real: about 70,000 npm downloads a week, 41,000 Windows downloads of 0.4.7, 81 `package.json` search hits, many in other people's projects, and detailed field reports. Downloads include bots and automated runs. That is still far less visible use than 37,800 stars suggest, and I could not read the star history.

**Coverage of our milestones** (from `02-blender-scope.md`) [J]:
- **0 Licence, comparison, scene core:** mostly (GPL-3.0-or-later, transactions, checks).
- **1 Asset gate:** about half. Has GLB, pivots and previews; lacks full FBX, collision shapes and normal maps.
- **2 Mesh operations, about 25 modifiers:** most, with roughly 15 equivalents.
- **3 UV and baking:** UV yes, baking no (their separate Hullyeah tool lists it).
- **4 Rigs and animation:** no (separate BoneDry tool). **5 `.blend` and nodes:** no. **6 Viewer, sculpting:** still previews only.

## 6. The three options
| | Build on it in Rust | Use it beside our tool | From zero in Blood |
|---|---|---|---|
| Time to useful modelling | Shortest | Short | Longest |
| Main cost | Keeping a fork of fast-moving code we did not write | Two scene models, and checking its output | Writing and proving a mesh kernel |
| Main risk | Upstream moves on and takes no patches | Format losses between tools | An early language, and hard boolean cases |
| Fits "Blender in Blood" | No | Yes | Yes |

**Recommendation [J]:** build ours in Blood and keep Sculta as a separate, replaceable program.
- **Copy the ideas:** few tools and a small language, corrected lines in errors, all-or-nothing edits, a change summary after every edit, asserts, and topic help.
- **Do better:** never lose UVs, textures or rigs silently; warn on every clamp; check booleans by volume and bounds as well as closed edges.
- **Go first where it is weak:** the asset gate and textured editing, before a large mesh kernel.
- **Licence:** both projects are GPL-3.0-or-later, so reusing its code with credit looks possible. Record that decision first.

**What would change my mind**
- *Towards building on Sculta:* it keeps UVs through edits, opens to patches or promises a stable library, and our Blood boolean tests go badly.
- *Towards ignoring it:* wrong booleans become more common in later versions, or it stalls.
- *Towards Blood alone:* a Blood kernel passes these same 92 cases and 5,000 random pairs.

## 7. Reproduce
Scripts are in `checks/sculta-eval/`. Use forward slashes and absolute paths. The fuzz runs by time, so a slower PC covers fewer pairs per seed.
```text
blender -b --factory-startup --python mkinputs.py -- IN          # test files
python run_cases.py SCULTA IN OUT                                 # cases.py
blender -b --factory-startup --python judge.py -- OUT             # compare
python fuzz.py SCULTA_MCP SCRIPTS WORK 60 1                        # seconds, seed (used 1, 2, 3)
```
Others: `formats.py` (file losses), `mcp_probe.py` (interface), `fuzz_blender.py`, `mkbig.py`, `bench.py`.

**Limits:** one Windows PC under load; few repeats on large timings; no Godot or Unreal import; no test of an AI model using Sculta on a full task; STEP, 3MF and printing features only touched. `cases.py` also holds five cases added after fuzzing, which the 92 leave out.
