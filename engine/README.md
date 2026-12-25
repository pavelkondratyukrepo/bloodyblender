# BloodyBlender engine: first spike

A 3D scene that an AI edits over MCP by running lists of operations. Written in Blood 0.0.22, tested on Windows only. This is a proof of the core described in `docs/CORE_DESIGN.md`, not yet a useful modeller.

**Do not keep real work in it yet.** On 2026-12-25 a separate agent found 10 faults (`docs/reports/10-engine-attack.md`), one of which could leave a saved project impossible to open. All 10 now have fixes, each with a test, but nobody else has checked them yet.

**The current build has not passed the full test run.** Microsoft Defender on the test PC blocks the built program as `Trojan:Win32/Bearfoos.A!ml`, a machine-learning label. That may well be a false alarm, but it has not been looked into, and nothing was done to get around it. Before the block, the 17 server tests passed once, over two builds that differ only in the wording of some messages. Not run on this code: the comparison with Blender, the attack script, and a release build of the server. The 51 Blood tests pass.

## Build, run, test

From Git Bash at the repo root:

```
bash engine/test.sh                     # everything, about 30-40 s; output goes to a temporary folder
source tools/win-env.sh && cd engine
export SOURCE_DATE_EPOCH=1              # without it, every C file is compiled again on each build
blood build bb.main --release -o bloody.exe
./bloody.exe serve PROJECT_DIR [OUTPUT_DIR]   # MCP on stdin and stdout
```

`PROJECT_DIR` holds the journal and is created if needed. Exported files go to `OUTPUT_DIR`, or `PROJECT_DIR/exports`.

## What works

- **Tools:** `find_ops`, `describe_op`, `run`, `query`, `check`, `history` (list, undo, compare).
- **Operations:** `add_box`, `add_cylinder`, `add_uv_sphere`, `transform`, `extrude`, `radial_array`, `delete`, `export_glb`. Schemas, help, search, validation and dispatch all come from `src/registry.blood`.
- **Runs** apply completely or not at all, with dry runs, revision checks and a reply that lists what changed. Undo adds a new revision, so it can be undone too.
- **Faces** are picked by tag, direction or position: `side & !normal:+x`, `max:z`.
- **Crashes:** a supervisor restarts the engine, which replays the journal and checks the scene hash of every record. The agent is told whether its run was saved, was not saved, or cannot be known, and which operation was in progress. `history` lists a `run_id` for each saved run.
- **Self-intersection** is found exactly. `run` warns and `check` fails.
- **Lost work is reported:** if the journal is shorter than at the last confirmed run, every reply says so until the next saved change.

## Spike tests

| | Test | Result |
|---|---|---|
| 1 | Random sessions: stale handles, undo hash | Pass: 8 fixed seeds of 150 steps against a separate model that predicts every outcome, handle, place and volume; each also replayed from the start |
| 2 | Typed errors, nothing half-applied | Pass: 56 bad runs, 37 malformed messages and 3,000 randomly damaged requests; the engine never stopped |
| 3 | Match Blender 5.2.2 | Pass: 23 objects built with Blender's own tools, compared on counts, bounds, area, volume, edges and surface distance (0.1 mm). Last run before the fixes |
| 4 | Move 1 of 10,000 objects | Pass: 1 object worked out again, under 1 ms |
| 5 | Edit one face of a 1M-triangle mesh | Pass: 32,332 bytes stored (limit 1 MB), same hash after undo; edit 190-240 ms, undo 3-5 ms |
| 6 | A fresh agent completes a task | Pass, one attempt: a table that matches Blender, in 14 calls where 6 would do |
| 7 | Killed or crashed in the middle | Pass: 12 kills from outside (about 7 land inside a run) and a crash at 4 chosen points; every confirmed run was kept |

Times are from release builds on a PC that was busy with other work, so treat them as rough. Under heavy load the same steps took up to ten times longer. Tests 4 and 5 call the engine directly, without MCP. Over MCP, measured before the fixes: adding 10,000 boxes in one run 0.26-0.31 s, exporting 1.1M triangles 0.16 s, and restarting after a kill with 20,000 operations and a 1M-triangle sphere to replay 0.5-0.6 s.

## What is missing

- `look` (images), and repeats and variables inside `run`.
- Checkpoints: a restart replays the whole journal, so it gets slower as a project grows.
- Normals, UVs, materials, modifiers, bevels and booleans. Exports have positions and triangles only.
- `extrude` only pushes outward, and is refused if the result would touch itself at an edge or corner.
- `run` looks for self-intersection in at most 100,000 triangles per run and says when it did not look. `check` has no limit; 1M triangles take about 2.3 s.
- `check` does not look for overlapping objects, odd scale or poor names.
- A project already damaged by the old handle fault still cannot be opened.
- Work lost from a shortened journal is reported, not recovered. An unfinished last line is kept in `journal.cut-N`.
- An engine that hangs, rather than stops, is not detected.
- One client over stdio. There is no window or network connection, so also no access token.
- Not tested: power failure, a really full disk (tests imitate failed writes), disks without hard links, or other systems. Development and release builds can open each other's projects; other versions are untested.

## Changes from the design

- **Edges have no attributes.** A mesh stores positions, corners, face starts and face tags. Edges are worked out when needed.
- **Strictness is stored per object but cannot be set,** because no operation can make an open mesh yet. Everything must be closed.
- **Undo also refuses reused handles.** Generations only go up, so an object made after an undo never gets a handle that was used before it.
- **Objects sit in a list with a separate "in use" list,** because Blood cannot lend out a value from inside an `Option`.
- **Progress is recorded by the caller between `start`, `step` and `finish`,** because a Blood function cannot catch its own error while passing on one from a callback.
- **An exported file is written under a temporary name, then the journal, then the file is moved into place.** If the move fails, the journal is cut back. After a crash in between, the restart finishes the move or removes the temporary file.
- **The journal is its own lock,** and is checked before and after each write, so moving or replacing it stops saving with a clear error.
- **Self-intersection is a warning, not a refusal.** The result is what was asked for, it can be a step towards something sound, and old journals must not depend on the check.
- **Nothing may be thinner than 0.001 mm in the scene,** counting the scale of all parents. This is not applied to runs already saved.
- **A journal that no longer gives the same hashes is refused.** A later engine that changes how a shape is built will need a migration step, or checkpoints.
- **All history stays in memory,** up to 4 GiB of mesh data; after that, runs that add data are refused.
- **`.glb` export refuses a mesh whose vertices would merge** when rounded to 32 bits.

## Sources

Parts of the mesh checks and shapes are adapted from Sculta v0.5.0 (GPL-3.0-or-later); each file names what it uses. `.glb` export is written from the Khronos glTF 2.0 specification.
