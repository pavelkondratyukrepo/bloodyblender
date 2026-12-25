# MCP server in Blood: spike, Blender baseline, design

Written 2026-12-25. **[M]** measured here, **[R]** read in code or docs, **[E]** my estimate or judgement.

## Verdict

1. **An MCP server in Blood on Windows is practical.** A 314-line server drives a real `blender_blood` scene and passes 47 of 47 checks. Most calls take under 1 ms [M].
2. **The protocol was the easy part.** The hard problem is state: a bug in any tool kills the process and the scene with it, and no existing file format saves a scene without loss [M].
3. **The interface alone does not justify a new application.** Most AI-first features below could be a Blender add-on. I tested rollback and a mesh check in Blender, and both work [M].
4. **`FAIR_TEST.md` needs a third side:** Blender with the same typed tools. Without it, a win cannot show whether the new application or just the better interface was responsible.

## What was built

- Path: `spikes/mcp/`.
- `server/main.blood` is the server, `client.py` the tests, `run.txt` the last result, `blender_baseline.py` the Blender timings, `server/*probe.blood` side tests.
- It depends on the real `blender_blood` package through a copied snapshot (`bb-snapshot/`), so the repo was not touched. No fake scene was needed. The snapshot is unlicensed demo code: do not carry it into the new project.
- Tools: `scene_summary`, `add_primitive`, `render_thumbnail` (PNG image content), `export_glb` (plain file names inside one folder only).
- Tested: handshake, every tool, malformed JSON, invalid UTF-8, 100,000-deep nesting, unknown method and tool, 11 kinds of bad argument, non-ASCII names, split and joined writes, 5 MB request and response, end of input. Stdout held only protocol lines; stderr was empty.

## Numbers [M]

Same stdio method for both servers. Other agents were using the machine, so expect noise. Spike figures cover two runs.

| | Blood spike | Blender MCP (Blender 5.2.2, already open) |
|---|---|---|
| Start to `initialize` reply | median 66-87 ms (23-188) | median 4.0 s (2.5-7.4) |
| `ping` | 0.05 ms | 2.4 ms |
| Trivial call that reaches the scene | 0.08 ms | 254 ms |
| Scene query, 3 objects | 0.09 ms | 253 ms, 2,055 bytes |
| Scene query, 203 objects | 1.0 ms, 42,368 bytes | 254 ms, 81,414 bytes |
| Add one cube | 0.08 ms | 254 ms |
| Add 180 cubes in one call | not possible (no batch tool) | 270 ms |
| Export `.glb`, 201 meshes | 4-6 ms | 1,144 ms |
| 512x384 image, 3 objects | 12-20 ms, 7,730-byte reply with the image | Workbench 506 ms, EEVEE 4.7 s, reply is only a file path |
| Screenshot returned as an image | none | window 1.8 s, 743 kB; 3D view 1.5 s, 638 kB |
| `tools/list` | 4 tools, 1,542 bytes | 26 tools, 18,957 bytes |

**How to read this fairly**
- The 250 ms is a polling timer in Blender's add-on, not Blender's speed. It is a preference: default 0.25 s, minimum 0.05 s, and 1 s once idle for 5 s [R].
- The renders differ: the spike uses a plain rasteriser, EEVEE does much more. The two scene queries also return different fields.
- Model thinking time will usually outweigh all of this [E]. Latency is not a strong reason to build a new tool.

**Blender's errors.** The text is good: Python tracebacks, `Did you mean: 'location'?`, lists of valid names. The weak points [M]:
- Failed code returns `isError: false`, with the error inside the text. A missing object returns outer `"ok"` and inner `"error"`.
- Unknown arguments are ignored silently. The spike rejects them by name.
- A script that fails half way keeps its earlier changes.
- `create_cube(size=0.0)` made a normal cube (area 6) with no warning.
- `render_thumbnail_to_path` wrote 512x384 although its code sets a 320-pixel limit, and it ignores the requested folder.

## Failures hit

- `blood pkg lock` ran past my 100 s limit; it then took 3 min 40 s. First check 51 s, first build 70 s; after a one-line edit 8.5 s and 40 s.
- `dependency 'blender_blood' requires capabilities .Clock, .Env, ... not granted`: permissions must be listed explicitly. Reasonable and clear.
- `jsonrpc.Handler` cannot be used: `impl method 'call' cannot declare 'needs'; traits are strictly pure`. A handler can neither write files nor run parallel work, so I used the package's parser with my own loop.
- **`blood trap: integer_overflow ... main.blood:217`, exit 101.** Traps cannot be caught. The next request got no reply and the scene was gone.
- **Saving loses data.** Showcase scene, 4 modifiers and 2 shader graphs: `.glb` kept 0 and 0, `.blend` kept 2 and 0.
- Floor grid lines show through solid objects in the demo's renderer, which could mislead an AI judging images.
- My own mistake: the first Blender run was killed by its time limit and left 122 scratch objects in the open Blender. I removed them and closed a render window my calls had opened. The scene, selection, settings and unsaved state match the start.

## Which Blender MCP tools matter

- **Keep the idea:** object list and detail, missing files, data-block summary, render, `.blend` inspection, documentation search, code execution.
- **Only there because Blender is a GUI app:** four `jump_to_*` tools, window screenshot, window layout as JSON. Six `*_for_cli` tools are copies that run in a background Blender.

## Design

**State.** Use one long-running process that owns the scene, plus files for safety: append every operation to a journal before replying, and save checkpoints in a native format that loses nothing. Because traps kill the process, a small supervisor should restart the engine, replay the journal and report the operation that crashed. Files alone would mean reloading for each call.

**Sharing with an open window.** The window should be another client of the same process, not a second owner. Loopback TCP works from Blood on Windows (0.05 ms round trip [M]). Give each change a revision number, refuse edits based on an old revision, and require a random session token. Blender's port 9876 asks for none [R], so any local program can run Python in it.

**Undo.** An AI needs named checkpoints and "return to revision N", not one-step undo, because the owner may edit in between. Copying the whole scene costs 61-78 ms at 491,000 vertices [M], fine for checkpoints but wasteful per operation. Share unchanged meshes instead.

**Tools, about 11:** `scene_query`, `scene_diff`, `op_search`, `op_describe`, `op_apply`, `checkpoint`, `restore`, `check`, `render_views`, `import_file`, `export_file`. Long work also needs progress and cancel; the spike handles one call at a time and has neither.

**Hundreds of operations.** At the measured size per tool (385 bytes in the spike, 729 in Blender), 300 tools would be 116-219 kB, very roughly 29-55k tokens [E]. So:
- `op_search("round the edges")` returns names with one line each; `op_describe` returns the schema, limits and an example for a few.
- `op_apply` takes a list of operations, runs all or none, and offers a dry run. Errors name the operation, field, value and allowed range, and suggest close names.
- Generate schemas, help and checks from the same Blood type so they cannot disagree.
- Clients that load tool schemas on demand reduce this problem, so measure before building much.

**Scripts.** Batches must support repeats and variables, or Python in Blender will beat them (180 cubes in one call). Do not offer arbitrary code with file, network or process access: a downloaded model can carry text that steers the AI. If scripting proves necessary, use a language that can only call scene operations, with time and memory limits. Blood has an early sandboxed `lua` package (not tested). Blender's own file says its sandbox "isn't really a sandbox" [R].

## AI-first features: new application or add-on?

| Feature | Blender MCP today | Needs a new application? |
|---|---|---|
| Typed operations, precise errors | Python, errors as text | No, add-on |
| Compact queries, filters, paging | Full dump, 81 kB at 203 objects | No, add-on |
| Scene diffs | None | No, though a change log inside the engine is cheaper and surer |
| Transactions with rollback | None; half-done changes stay | No. `undo_push` and `undo` restored a changed scene exactly [M, one simple headless case] |
| Checks: non-manifold, UV overlap, scale, names | Write them in Python | No. Non-manifold check: 1.75 s for 490,000 faces [M] |
| Fast multi-angle previews | One slow image, path only | No, add-on; a small engine can be faster |
| Deterministic replay | None | Partly. Logging typed operations is an add-on; same result across versions needs control of the engine |
| Every feature works without a window | Many operators need a UI context | Partly; the data API and `bmesh` avoid much of it |
| Fast start, many isolated copies | 4 s for the server, plus Blender | Yes, this favours a small engine |
| Owning the code and format | No | Yes |

So the case for a new application is ownership, exact replay, fast isolated copies and the wish to build it. It is not that Blender cannot be made AI-friendly.

## Critique of `docs/FAIR_TEST.md`

**Favours our tool**
- The Coliseum is both our development target and the test. Freeze the tool first, then use tasks nobody building it has seen.
- Factory settings include the 250 ms timer (1 s when idle). Set it to 0.05 s, or report tool time and thinking time separately.
- Blender's render tools return a path. Without a file-reading tool, that side sees only large screenshots.
- `CLAUDE.md` here tells every agent that we want to replace Blender. Run contestants from a neutral folder.
- Scoring only the `.glb` ignores editable modifiers and procedural materials, which are Blender strengths.

**Favours Blender**
- The model already knows Blender from training, and its server ships the full manual. This cannot be evened out, only stated.
- The answer key and both final renders are made in Blender. Check the `.glb` files in a second program, such as Godot.
- "A tie goes to Blender" is right, but "tie" and "win" need numbers before the first run.

**Cannot be measured as written**
- Three runs per side cannot reach 5% significance: even a complete win gives p = 0.1 (two-sided permutation test). Use at least five.
- `.glb` files split vertices at sharp edges and UV seams, so a sound cube looks full of holes. Merge vertices by position before checking for non-manifold edges.
- "Overlapping parts" needs a definition, since real buildings overlap on purpose. "Flipped normals" is unclear on open surfaces.
- Error counts will miss Blender failures unless the scorer reads the inner `status`.
- Blind judging fails if part names or style give the side away. Strip names and shuffle order.

**Missing rules:** which other tools are allowed (a shell would let our side run Blender), what happens after a crash, an idle machine for timings, and whether "empty scene" includes the default cube.

## Benchmark proposal (not run)

Three sides: stock Blender MCP, Blender with our typed tools as an add-on, and our tool. Five runs each, order shuffled, tool versions frozen, tasks revealed afterwards.

1. Crate to exact dimensions, bevelled, UVs without overlap
2. Repair a broken mesh: holes, flipped faces, duplicate vertices
3. Clean up a messy AI-generated model to a triangle budget
4. Modular wall, corner and door that meet on a grid
5. Change one part of an existing 200-object scene and nothing else
6. Three LODs and a collision mesh
7. Find and explain five planted faults, without fixing them
8. Rig and weight a simple arm (our tool may fail; that counts)

Measure: pass or fail per requirement from a script, unwanted changes, tool calls, tokens (input, output and image separately), tool time and total time, errors and recoveries, crashes. Report every run. Decide the winning margin first.

## Not tested

A real Claude client (only my own test client), cancel and progress, parallel work, supervisor and journal, a Studio window as a client, checkpoint sharing, `lua`, Blender's timer at 0.05 s, Blender undo in the live window or on large scenes, and Sculta.
