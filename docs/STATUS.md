# Status

Updated 2026-12-25.

## Done
- Demo (`blender-blood`, commit `ac16571`) ported to Windows: builds, 89/89 tests (9 Metal-only ones return early), Studio, MP4 export, CPython scripts. File export runs, but its `.blend` files crash real Blender and FBX comes in 100x too small (see the audit). Kept locally as a patch, not published, because it contains lines of the unlicensed demo.

## In progress
Reports in `docs/reports/`:
1. `01-codebase-audit.md`: DONE, already in `docs/reports/`
2. `02-blender-scope.md`: DONE, already in `docs/reports/`
3. `03-mcp.md`: DONE, already in `docs/reports/`
4. `04-blood-platform.md`: DONE, in `docs/reports/`

The Richmond Coliseum reference scene is DONE in real Blender, in `checks/scenes/richmond-coliseum/`: 285,992 triangles, plan from OpenStreetMap, heights estimated from photos.

A sixth agent is testing Sculta 0.5.0 (`D:\GameDevTools\sculta-0.5.0`, checksum verified) in `docs/reports/05-sculta.md`: DONE.

A seventh agent mapped Sculta's source for a port: DONE, `docs/reports/06-sculta-port-map.md`.

## Findings so far
- **blood-blender tested on Windows** (`docs/reports/09-blood-blender-tested.md`): runs without its window as trimmed builds after a small patch. 17 of 22 modelling cases match Blender 5.2.2; the main session reran 11 with the same outcome. The full build has not succeeded here. Its MCP design (8 tools, 5 KB) is close to ours.
- **Six Blood projects tested on Windows** (`docs/reports/08-blood-projects-tested.md`): five work. Use blood-earcut (64-bit call, `conforming` on), and bgpu for the viewport. Take booleans, extrude and inset from sculta-blood, but not its subdivision, solidify or bevel, which give wrong shapes without an error. bloodvh is 32-bit: picking only.
- Retina built but gave no picture: it needs the Vulkan SDK and Open Image Denoise 2.5, both downloads needing an OK.
- **First engine spike built** in `engine/` (about 4,100 lines of Blood): spike tests 1-5 and 7 pass, rerun by the main session. Test 6 passed once. **The independent attack found 10 faults, one critical** (`docs/reports/10-engine-attack.md`): extrude held up in 3,381 comparisons with Blender, but a run that adds and deletes the same object makes the project unreadable (reproduced by the main session). Fixes for all 10 are on the branch `engine-fixes`, **not merged**: their Blood tests pass, but Microsoft Defender quarantines the built program (`Trojan:Win32/Bearfoos.A!ml`, a machine-learning label, twice on 2026-12-25), so the MCP tests, the Blender comparison and `attack.py` have not run on the final code. Do not work around the block, and do not rebuild or run the engine until Pavel has decided.
- **Biggest finding: `lassejlv/blood-blender` is already porting Blender 5.3.1 to Blood with an MCP server** (GPL-3.0, Linux and macOS, about 2,040 commits in its first 21 hours, claims 50.4% of its feature list). Not run or checked here. See `docs/reports/07-blood-projects.md`. Do not go beyond the first spike in `engine/` until Pavel has chosen a direction.
- Blood: about as fast as C, quick checks, but not a safe product bet. A compiler bug (`f(v, g(mut v))`) gives wrong answers silently. `pkg/ui` is not ready for an editor.
- Sculta: good, and best used beside our tool. 3 of 5,353 random boolean pairs were silently wrong, and edits drop UVs.
- Port map: write our core fresh, port selected Sculta functions, and carry over its tests. Do not port line by line. Several of its ideas belong in our design. Sculta has no rigging, animation or baking.
- `checks/compare/compare_glb.py` compares two `.glb` files in Blender. Its test plants 16 faults plus a junk file and catches all of them, and the Coliseum matches itself.
- MCP spike: an MCP server in Blood works on Windows (47 of 47 checks, most calls under 1 ms). But a bug in any tool kills the process and loses the scene, so a journal and supervisor are needed. Most AI-first features could be a Blender add-on; the case for a new app is ownership, exact replay, fast isolated copies and wanting to build it. Spike saved in `spikes/mcp/`; it needs the demo to build.
- Demo audit: start clean. All 7 `.blend` files the auditor exported crash Blender 5.2.2; import can silently swap meshes; no CLI command edits a scene. The report proposes 6 quality gates for the new project.
- Scope report: full Blender parity is unrealistic (about 3.5M lines; proving it right is the limit). An AI-first game-asset suite of roughly 165-265k lines can be built in stages. All estimates.
- Closest rival: Sculta (`wrong-nebula/sculta`, Rust, GPL-3.0, MCP server, since 2026-12-02, about 37.8k stars). Not run here yet; try it before writing mesh code.
- The demo's `SPEC.md` says Blender's GPL source was inspected, so do not reuse its code.
- Blender MCP connection works (Blender 5.2.2, port 9876).

- Basalt (`osfv/basalt`, Blood 0.0.22, MIT, released 2026-12-24) is a CPU terrain renderer and viewer for Windows, and what first gave Pavel the idea for this project. Its author reports 24-31 FPS at 1080p on an i5-11400F. Not run here.

## Direction from Pavel
- 2026-12-25: add a small local "fixer" model for Blood errors as a side project. See `fixer/README.md`. Pavel also wants to try direct weight editing: do it after the untrained baseline. No Claude-written fixes as training answers. Approved downloads: Qwen2.5-Coder-1.5B-Instruct (`2e1fd397`, Apache-2.0) and PyTorch 2.14.1 for CUDA 13.0, kept in `D:\GameDevTools\fixer`.
- 2026-12-25: approved downloading, building and running `blood-blender` (pinned `536c3f4`). An agent is testing it on Windows and will write `docs/reports/09-blood-blender-tested.md`.
- 2026-12-25: approved downloading and using sculta-blood, bloodmesh (ideas only), retina, bgpu, bloodvh and blood-earcut. An agent is testing them on Windows and will write `docs/reports/08-blood-projects-tested.md`.
- 2026-12-25: approved adapting Basalt's rendering code, with credit. Use it for the picture step (`look`) and later the viewer window, after the engine core passes.
- 2026-12-25: standing permission to commit, push and merge our own work. Nothing that strangers send to our repo (issues, pull requests, reports) gets merged or run without an OK from Pavel, because of AI poisoning. Sculta and other established projects are not the concern.
- 2026-12-25: approved using Sculta's code as a base, but rebuilt in Blood, not as Rust. Rules are in `CLAUDE.md`.
- 2026-12-25: this is a curiosity and learning project. Worst case, it goes on GitHub for someone else to take over, so keep it understandable to a stranger. Publish only when Pavel asks.
- 2026-12-25: keep going with, or at least explore further, a Blender for agents written in Blood. Sculta is a comparison and a source of ideas, not a reason to drop Blood by default.
- 2026-12-25: many agents and a virus scan are sharing the PC. Treat timings taken now as rough, and rerun the ones that matter when it is quiet. Do not change antivirus settings.
- 2026-12-25: the comparison with Blender MCP must be fair; rules are in `docs/FAIR_TEST.md`. Agents may use the Blender MCP tools.
- 2026-12-25: use the Richmond Coliseum (Richmond, Virginia) as the test scene and test renders. Build it in Blender first; our tool must then reproduce it.
- 2026-12-25: judge feasibility by what AI agents can build now, not by human developer-years. Estimate writing cost and verification cost separately.

- 2026-12-25: the goal is a full modern Blender in an agentic coding language, driven by AI. Small slices are steps towards that, not the end goal.

- 2026-12-25: blender-blood was only an agent-swarm demo (agy); Pavel expects us to do much better.

## Working assumption (Sculta result still open)
Do not extend the demo (confirmed by the audit). Use blender-blood for lessons and comparison only: it has no license, so do not copy its code without the author's permission. Code written here for the Windows port (`native/mf_muxer_win.c`, `native/metal_stub_win.c`) is ours.

## Decisions
- 2026-12-25: the name is BloodyBlender, public at `github.com/pavelkondratyukrepo/bloodyblender`.
- 2026-12-25: license is GPL-3.0-or-later.
- 2026-12-25: Pavel approved downloading Sculta 0.5.0 (`sculta-windows-x86_64.zip`) to test it and add it to the fair test as a third contestant. If it is good enough, consider building on it.
- 2026-12-25: this folder (`blood testing`) is the new project. The `blender-blood/` clone was deleted on 2026-12-25 with Pavel's approval. Our Windows patch for it is in `archive/` (local only).

## Design
`docs/CORE_DESIGN.md` describes the core and a small spike with pass/fail tests. An agent is building the spike in `engine/`; nothing there is proven until a second agent has tried to break it.

## Next
Work through this without waiting, and leave anything that needs an answer under "Waiting for Pavel".

1. Follow `docs/PLAN.md` once Pavel has agreed. Its first step is blocked by Defender.
2. Fixer: **paused.** Trained 1.5B: 34 of 51 planted mistakes, 3 of 40 programs with unplanted ones (untrained 7B: 7). Direct weight editing: no gain. Not connected to agents (`fixer/README.md`). A table of wrongly guessed names went into the Blood skill instead.
3. Done: the speed tests were repeated on a quieter PC. Blood took 0.90 to 1.08 times as long as C (report 04).
4. **Before merging `engine-fixes`:** repair the problems in `docs/reports/11-engine-fixes-review.md` (read-only review: 1 high, 4 medium, 5 low). The high one, confirmed in the code by the main session: the stricter name rule also runs while an old project is replayed, so a project with, say, a wide Japanese space in a name is refused. Then run the list at the end of that report. These are changes to how work is saved, so write them only when they can be tested.

Pavel's instruction: keep working until told otherwise, unless something is truly blocked. Stop a line of work if its tests keep failing for the same reason, and record that as a finding instead of pushing on.

Limits: ask before new downloads (bigger local models are approved), no outside contributions, no force-push, nothing published outside this repo.

## Waiting for Pavel
- **Defender blocks our own engine.** Probably a false alarm: the source uses only files, its own restart, a clock and random numbers, with no network or native code. That is a reading of the source, not proof. Only Pavel changes antivirus settings.
- **Direction:** `docs/PLAN.md` proposes our own core filled with tested parts from blood-blender.
- Retina needs the Vulkan SDK and Open Image Denoise 2.5 (asked).
