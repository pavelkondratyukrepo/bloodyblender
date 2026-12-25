# What a full, AI-driven Blender in Blood would take

Written 2026-12-25. Labels: **[M]** measured here, **[S]** sourced, **[E]** my estimate.

## Verdict

1. **A full-parity port: no, even with AI agents.** Typing it is not the problem: about 3.5M lines [E] is roughly 85 hours of raw output. The blockers are proving it right, driving GPUs, the add-on/Python API, writing `.blend` files, and keeping up with 11,687 upstream commits a year [M]. At the per-line cost of the best public AI ports it is about $700k of API use [E].
2. **An AI-first 3D suite for game assets: buildable in stages, about 165-265k lines [E].** Making AI the main user helps, because it removes much of the code only a human can judge. Expect roughly $35-55k at those same rates [E]; cheaper models or tighter loops could lower that, and nobody has shown by how much for this kind of work.
3. **It will not save the owner time soon.** Blender already runs headless, its official MCP server has a background mode, and a Rust project (Sculta) is three weeks into the same idea. The honest reasons to do this are owning the code, learning, and enjoying it.
4. **Settle the licence first.** This repo has none, and its own SPEC says Blender's GPL source was inspected to build it.

Suggested gate: build milestones 0 and 1 below, then decide with real cost and defect numbers.

## 1. Blender's size

Version 5.2.2, commit `d13f752e3b9c`, the installed build. Byte sizes come from the [GitHub API tree](https://api.github.com/repos/blender/blender/git/trees/d13f752e3b9c4f8c261cda552b1021f8bcc0382c?recursive=1) [M]; lines are bytes times a sampled lines-per-byte ratio [E, about ±5-10%], leaving out four huge data tables. Lines include comments and blanks.

| Part | Lines [E] | | Part | Lines [E] |
|---|---|---|---|---|
| `source/blender` | 2,830k | | `scripts` (Python) | 285k [M, installed] |
| `intern/cycles` | 237k | | `extern` (vendored) | 568k |
| other `intern` | 175k | | **Own code, without `extern`** | **about 3.5M** |

- OpenHub reports [5.0M total lines, 3.7M code](https://openhub.net/p/blender/analyses/latest/languages_summary) [S, via search result, its scope differs from mine].
- 168,973 commits and about 1,643 contributors on the [mirror](https://github.com/blender/blender) [M, GitHub counts by email]. [Started 1994, open source since 2002](https://en.wikipedia.org/wiki/Blender_(software)) [S].
- 149 version pins in [`versions.cmake`](https://github.com/blender/blender/blob/v5.2.2/build_files/build_environment/cmake/versions.cmake) [M, includes build tools]. The big ones: OpenSubdiv, OpenVDB, Embree, OIDN, USD, MaterialX, OSL, LLVM, OpenColorIO, OpenImageIO, Alembic, FFmpeg, Manifold, OpenPGL, TBB, Ceres, HIP-RT, Python, NumPy. OptiX comes from the GPU vendor.

**User-facing surface, counted in the installed 5.2.2 [M]:**

| Item | Count | Item | Count |
|---|---|---|---|
| Operators | 2,499 in 77 modules | Node types | 564 (geometry 266, shader 100, compositor 90, function 55) |
| Operator parameters | 6,228 | Modifiers | 83 (57 without Grease Pencil/Line Art) |
| RNA types | 4,012, of which 1,947 are panels, menus or headers | Constraints / editors | 29 / 19 |
| RNA properties / functions (non-UI) | 10,747 / 2,202 | Largest operator modules | object 250, node 182, mesh 167 |

## 2. What shrinks when AI is the user

| Mostly for human hands | Lines [E] | With AI driving |
|---|---|---|
| Editor windows (`space_*`) | 217k | Becomes one viewer plus structured queries |
| Sculpt and paint brushes | 117k | Changes shape: masks, displacement, remesh by parameters |
| Interface toolkit, screens, gizmos | 111k | Mostly gone |
| Window system, OS layer, fonts | 137k | Small viewer window only |
| Panels, menus, keymaps, presets (Python) | 75k | Replaced by a tool schema |
| Interactive transform, viewport overlays | 76k | Numeric transforms; keep a few overlays for screenshots |
| UI-only add-ons, extension manager | 34k | Drop |
| **Total** | **about 765k, 22% of own code** | |

- Not all of `editors/` goes: mesh, object, UV and animation operators live there and hold real logic.
- Operators are also shaped for hands. In background mode, across object and edit mode, only 862 of 2,499 accept being called [M; a low bound, since pose, sculpt and editor contexts were not set up]. An AI suite should use plain functions with inputs and outputs, not copy `bpy.ops`.
- AI still needs to see: numbered views, wireframe, UV and weight overlays. The owner still needs a viewer to approve results.

## 3. "Full" for a Godot/Unreal developer

- **Must have:** mesh editing, about 25 of the 57 modifiers, UVs, materials that survive glTF, texture baking, armatures, weights, actions, shape keys, glTF in and out, FBX in, collision/LOD output, `.blend` reading, preview renders.
- **Good later:** geometry nodes, automatic rigs, retargeting, sculpt-like operations, simple baked simulation, USD.
- **Would not be missed:** Freestyle, video editor, Grease Pencil, motion tracking, compositor, Mantaflow, texture nodes: about 270k lines, 8% [E]. Also Cycles' film features and multi-vendor GPU support, Alembic, VR, and `bpy` compatibility if add-ons are not needed.
- **The loss that would be felt:** add-ons. Without `bpy`, no existing Blender add-on or tutorial script works.

## 4. Cost and checkability by subsystem

Assumptions [E]: one Blood line per Blender line, 12 output tokens per line (this repo averages 40 bytes a line [M]), 7.25 s per 1,000 tokens. "Raw" is typing only. "Realistic" uses 900-1,400 output tokens per finished line, the range of the two projects in section 5 that published totals. Agents = how many can work without editing the same files.

Check class: **(a)** automatic against headless Blender, **(b)** partly, **(c)** needs human judgement.

| Subsystem | Lines | Raw tokens / time | Realistic tokens | Agents | Check | How an agent would know it is right |
|---|---|---|---|---|---|---|
| Mesh and object editing | 210k | 2.5M / 5 h | 190-290M | 6-10 | a/b | Compare topology, volume, surface distance. Bevel and boolean corner cases differ legitimately |
| Modifiers | 61k | 0.7M / 1.5 h | 55-85M | 15+ | a | Same mesh and settings, compare output |
| Geometry nodes | 121k | 1.5M / 3 h | 110-170M | 15+ after the evaluator | a | Compare per node, then random graphs |
| UV | 24k | 0.3M / 0.6 h | 20-35M | 2-3 | b | Measure stretch, overlap and packing; seam choice is taste |
| Animation, rigging, Rigify | 171k | 2.1M / 4 h | 155-240M | 5-8 | a/b | Compare bone matrices and skinned vertices per frame; weight quality is taste |
| Import/export | 113k | 1.4M / 3 h | 100-160M | 6 (one per format) | a/b | Round trips, Khronos validator, then load in Godot and Unreal |
| `.blend` format | 108k | 1.3M / 3 h | 95-150M | 3-4 | read a, write b | Read: compare with `bpy.data`. Write: Blender must open it with nothing lost |
| Cycles | 237k | 2.8M / 6 h | 215-330M | 6-8 | b | Compare noise-free averages with a tolerance; light and shader bugs hide in noise |
| EEVEE and GPU layer | 230k | 2.8M / 6 h | 205-320M | 4-6 | b | Image comparison, but only for the GPU in this PC |
| Compositor | 69k | 0.8M / 2 h | 60-95M | 10+ | a | Pixel comparison per node |
| Simulation | 60k | 0.7M / 1.5 h | 55-85M | 4 | b/c | Conservation and stability tests; exact match is unrealistic |
| Sculpt and paint | 117k | 1.4M / 3 h | 105-165M | 4-5 | c | Results are testable, feel is not |
| Python API | 323k | 3.9M / 8 h | 290-450M | 5-8 | a in breadth | Real add-ons are the test, and their number is open-ended |
| UI | 616k | 7.4M / 15 h | 555-860M | 8-10 | c | Screenshots catch breakage, not usability |
| Core (kernel, math, images) | 535k | 6.4M / 13 h | 480-750M | 2-4 early | b | Only through everything above; it is the serial bottleneck |
| **All own code (incl. unlisted)** | **3.5M** | **42M / 85 h** | **3.2-4.9B** | | | 265-415 days of output for one agent |

**Is Blender a good oracle? Yes, on this machine [M].** I ran 61 checks in two separate Blender processes, and all 61 were identical: 55 modifiers, 2 UV unwraps, 1 GLB export, and Cycles CPU, EEVEE and Workbench images. Only 27 of the modifier cases changed the mesh in my simple setup; the other 28 need proper inputs before they test anything. Bevel evaluated at 72-82 meshes a second. The oracle is cheap; writing good test cases and tolerances is the work.

**The catch:** exact matches need the same algorithm, which in practice means translating GPL code. An independent design can only be checked by measurements (closed, volume, surface distance), which lets subtle errors through.

**What AI speed does not remove**
- *Libraries:* bind Manifold, Embree, OIDN, OpenSubdiv and ufbx, do not rewrite them. They are C or C++, so Blood needs C wrappers and Windows builds (report 04).
- *GPUs:* Blender carries Vulkan, Metal and OpenGL backends (about 70k lines) and Cycles device code. Agents can test only hardware they can run on.
- *Compatibility:* Blender keeps about 49k lines [E] just to upgrade old `.blend` files, and each release adds more.
- *Money and upkeep:* tokens, plus long test runs, on a pre-alpha language that will itself change.

## 5. Evidence from large AI-built codebases

| Project | Vendor or author says | Independent view |
|---|---|---|
| [Anthropic C compiler](https://www.anthropic.com/engineering/building-c-compiler): 100k lines of Rust, 16 agents, 2 weeks | Just under $20k, 140M output tokens, about 99% on most test suites, GCC used as oracle. New fixes "often" broke old features | [One blogger's test](https://harshanu.space/en/tech/ccc-vs-gcc): SQLite results correct but 737-1,242x slower than GCC; Linux compiled but failed to link |
| [Bun, Zig to Rust](https://bun.com/blog/bun-in-rust): 535k to about 780k lines, 11 days | About $165k, 690M output tokens, full test suite passing, 19 regressions afterwards, all fixed (Bun is owned by Anthropic) | [Zig's creator](https://andrewkelley.me/post/my-thoughts-bun-rust-rewrite.html) objects that it shipped unreviewed on trust in tests (a rival's view) |
| [Ladybird JS front end](https://ladybird.org/posts/adopting-rust/): 25k lines, 2 weeks | Human-directed; byte-identical output, 0 regressions on about 65k tests; code reads as translated C++ | None found |
| [Cursor FastRender browser](https://simonwillison.net/2026/jan/19/scaling-long-running-autonomous-coding): 1M+ lines in about a week | Presented as an experiment | [SIG audit](https://www.softwareimprovementgroup.com/blog/quality-of-fastrender/): maintainability 1.3 of 5, in the worst 5% measured; [build problems reported](https://www.theregister.com/2026/01/26/cursor_opinion/) |
| [Python to TypeScript port](https://claude.com/blog/ai-code-migration): 165k lines | About 27M tokens for the main port, checked by comparing every command's output | None found |

- **Pattern:** translating existing code against a large, ready-made test suite works. Building from scratch at scale gives code that runs but is slow, tangled or fragile.
- Both projects with full figures land near **$0.20 per finished line** and about 900-1,400 output tokens per line, some 100 times raw typing. The TypeScript port was far cheaper, so a tight oracle matters more than agent count.
- **Local data point [M]:** this repo has 3 commits over 75 minutes, the first already 33k lines, so real build time is unknown. It is 36k lines, about 1% of Blender's own code, so "16 modifiers" and "Cycles" there are small versions.

## 6. Licence facts (not legal advice)

- Blender's source is GPL-2.0-or-later and the binary GPL-3.0-or-later (installed `copyright.txt`, `license/license.md`). Cycles is [Apache 2.0](https://www.blender.org/support/faq/) [S, via search result].
- **(a) Translating the source.** US law lists "translation" first among [derivative works](https://www.law.cornell.edu/uscode/text/17/101). Plan on a Blood translation being GPL. That is fine for a free tool, and [games and art made with it stay the owner's](https://docs.blender.org/manual/en/latest/getting_started/about/license.html) [S, via search result].
- **(b) Clean-room from documentation.** Generally allowed, since copyright covers code, not ideas. But it needs a writer who has not used the source, and AI models have probably seen Blender's. The [chardet rewrite dispute](https://lwn.net/Articles/1061534/) shows this is unsettled. Uncertain.
- **(c) `.blend` files.** Reading and writing a format is generally not copying the program, and the files describe their own layout. Copying Blender's upgrade code would be.
- **(d) This repo.** Upstream has [no licence](https://api.github.com/repos/codejunkie99/blender-blood) [M]. GitHub's terms allow viewing and forking there; otherwise [nobody may reproduce, distribute or make derivative works](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). In addition, `SPEC.md` line 10 says "We inspected `blender/blender`" to "extract the proven core algorithms", so a clean-room claim is not available and GPL duties may apply.
- **Do this:** ask the author for GPL-3.0-or-later, or start clean under it. That also makes reading Blender's source legitimate, which improves section 4's checks.

## 7. Earlier attempts and smaller alternatives

- **Forks survive by following Blender, not rewriting it:** [Bforartists](https://github.com/Bforartists/Bforartists) and [UPBGE](https://github.com/UPBGE/upbge) (both since 2015) and [Goo Engine](https://github.com/dillongoostudios/goo-engine) are active [M].
- **Focused tools survive by staying small:** [Blockbench](https://github.com/JannisX11/blockbench) (low-poly) and [Dust3D](https://github.com/huxingyi/dust3d) are active [M]. I found no finished reimplementation of Blender.
- **Closest rival: [Sculta](https://github.com/wrong-nebula/sculta)** (was Forma), Rust, GPL-3.0, begun 2 December 2026: 756 commits, about 195k lines of Rust [E], a 4-tool MCP server, booleans, bevels, UVs, 20 formats, no GUI. Sister tools cover [LODs, UVs, baking and collision](https://github.com/wrong-nebula/hullyeah), [rigging](https://github.com/wrong-nebula/bonedry) and [rendering](https://github.com/wrong-nebula/jolteon). Its speed claims are the author's, and a [review found no independent check](https://aitoolsrecap.com/Blog/forma-rust-blender-rewrite-for-agents). `.blend` import and FBX export still need Blender. Its [issue list](https://github.com/wrong-nebula/sculta/issues) shows the expected trouble: torn shells, lost watertightness, invalid STEP. Try it before writing any mesh code.

## 8. Ranking and order of attack

Value to this owner (1-5) divided by difficulty of proving it right (1-5) [E]:

| Rank | Subsystem | V / D | Rank | Subsystem | V / D |
|---|---|---|---|---|---|
| 1 | Import/export, asset checks | 5 / 2 | 7 | Mesh editing | 5 / 3 |
| 2 | Modifiers | 4 / 2 | 8 | Cycles subset for baking | 3 / 3 |
| 3 | `.blend` reading | 4 / 2 | 9 | EEVEE-like preview | 2 / 4 |
| 4 | Geometry nodes | 3 / 2 | 10 | Simulation | 1 / 4 |
| 5 | UV | 4 / 3 | 11 | Sculpt, full UI | 2 / 5 |
| 6 | Animation and rigging | 4 / 3 | 12 | Python API | 1 / 5 |

The compositor is easy to check but worth little here. Milestones follow this order except where one needs another. Each is usable alone and must pass a Blender 5.2.2 comparison before the next starts:

| # | Milestone | Lines [E] | What Blender or the engines already do | Worth it alone? |
|---|---|---|---|---|
| 0 | Licence, comparison harness, scene core | 5-10k | Blender's own Python tests are a model | Yes, it is the decision tool |
| 1 | Asset gate: glTF in/out, FBX in, scale, pivot, normal and UV checks, collision, thumbnails | 10-20k | A Blender script does this now: starts in 1.1-4.7 s, GLB round trip 0.9-2.8 s [M]. Godot [makes LODs on import](https://docs.godotengine.org/en/stable/tutorials/3d/mesh_lod.html) | Small win: speed, strict pass/fail |
| 2 | Mesh operations and about 25 modifiers, called as functions | 40-60k | Fully covered by Blender; mostly by Sculta | Only as a step |
| 3 | UV unwrap, packing, CPU texture baking | 20-30k | Covered; Blender baking is awkward to script | Maybe, best AI-tool gap |
| 4 | Skeletons, weights, actions, retargeting, glTF skins | 25-40k | Covered, but depends on modes and selection, which AI often gets wrong | Maybe |
| 5 | `.blend` reading (5.2 first), node evaluator | 40-65k | Godot reads `.blend` [through Blender](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/available_formats.html) | Only as a step |
| 6 | GPU preview, small viewer, parameter-based sculpting | 25-40k | Blender is far ahead | No, only for the goal |

**None of these slices beats Blender plus MCP on benefit alone.** The official server already includes [`execute_blender_code_for_cli`](https://projects.blender.org/lab/blender_mcp/raw/branch/main/mcp/blmcp/tools/execute_blender_code.py), which runs code in background Blender. For the practical need, a set of tested headless Blender scripts would give most of milestone 1 in a few hundred lines, and those scripts double as the oracle for milestone 0.

## 9. What exactly blocks "full"

1. **Python API and add-ons:** 10,747 properties and 2,202 functions, tested only by other people's code. No finish line.
2. **GPU rendering (EEVEE, Cycles devices):** correctness depends on hardware and drivers the agents cannot reach.
3. **Writing `.blend` without loss:** needs every data type, including unsupported ones, and tracks each release.
4. **Sculpt feel and UI quality:** no automatic judge. AI use lets most of this be dropped rather than solved.
5. **Upkeep:** upstream averages about 32 commits a day [M]. "Modern" parity is a moving target for one person paying for tokens.

Drop 1, 2 and 4 from "full", and make 3 read-only, and the goal becomes the 165-265k line suite above. That version is realistic to attempt. It would be a different, smaller program for AI and games, not Blender in another language.

## Not confirmed

- blender.org, docs.blender.org, openhub.net and gnu.org refused or timed out, so statements marked "via search result" come from search summaries. The FSF's own wording on translation was not read.
- Not tested: Sculta itself, and Blood's ability to bind C++ libraries (report 04).
- The main scripts are in `checks/blender-oracle/`.
