# 10. Attack on the engine spike

2026-12-25. Written by an agent that did not write `engine/`. Commit `ca2b292`, Blood 0.0.22, Blender 5.2.2, development build, Windows. Nothing in `engine/` was changed.

## Verdict

**The geometry core is good. The journal has one fault that loses a whole project, and it must be fixed before anyone keeps work in this engine.** Adding and deleting an object in the same run, then making one more run, leaves a project that cannot be opened again, although both runs were answered as fine. This breaks spike test 7 ("a restart restores every operation that was confirmed").

A second fault reports a saved run as an error, so an agent that tries again applies it twice. A third accepts solids that pass through themselves, with a wrong volume and no warning. Apart from self-overlap, I found no wrong extrude in 3,381 compared with Blender.

The test suite is real but thin: it caught 5 of 12 faults I planted.

## Faults, worst first

Run `python checks/engine-attack/attack.py path/to/bloody.exe [number]`. Every fault in this table reproduced 2 times out of 2.

| # | Severity | Fault | Where |
|---|---|---|---|
| 1 | Critical | **Confirmed work becomes unreadable.** `run [add_box tmp, delete tmp]` answers `unchanged`; `run [add_box real]` answers `committed`. After a restart or crash: "replaying record 1 gave a different scene". The first run used up a handle but was not written to the journal, so replay gives the next object another handle and the hash differs. The message blames a changed engine version, which is wrong. | `engine.blood:201` (`commit` with no changes), `server.blood:110` |
| 2 | High | **A saved run is answered as an error.** The engine crashes after saving, and the restarted one cannot open the project because a second server took it. The reply is only "The engine could not start", without saying the run may be saved. Repeating the extrude applied it twice (volume 12, then 16). With a real second server waiting, 8 of 12 tries hit this. | `supervisor.blood:155-160` |
| 3 | High | **Solids that pass through themselves are accepted.** Pushing one arm of a U through the other gives volume 40 instead of 36, `closed: true`, `ok: true`, no warning. One extrude on a new 6-sided prism (`top \| bottom \| normal:+x`) leaves loose sheets with no thickness. Blender builds the same mesh, so this is a missing check, not a wrong extrude. `check` lists it under `not_checked`; the `run` reply says nothing. | `shapes.blood:107`, `check.blood:44` |
| 4 | Medium | **A failed run still replaces the exported file.** If the journal cannot be written, the reply is "the run was undone", but the old `.glb` is already overwritten, or a new one left behind. | `server.blood:99-121` |
| 5 | Medium | **A shortened journal drops a confirmed run silently.** Remove the last byte: 3 confirmed runs, 2 left, no notice. The engine counts `dropped_bytes`, but the supervisor ignores it. The unit test treats this as correct. | `journal.blood:152`, `supervisor.blood:37-55` |
| 6 | Medium | **Export destroys `NAME.glb.part`.** Any file of that name is overwritten and removed. If it is a hard link, the target outside the output folder is overwritten. | `journal.blood:218`, `:230` |
| 7 | Medium | **The lock file can be deleted while in use.** Two engines then own one project, both answer `committed`, and one run is lost. Renaming `journal.log` while it is open also works, and later runs go to the renamed file. | `journal.blood:102-122` |
| 8 | Low | **Objects can shrink to nothing.** Scale 0.0001 on each of a few nested parents gives `min_m` equal to `max_m`, `ok: true` and no warning. At 25 levels `volume_m3` is `null`, because `tidy_size` overflows. Only the upper size limit is checked. | `engine.blood:91`, `reply.blood:13` |
| 9 | Low | **`max:z` can take lower faces.** The tolerance is a billionth of the object's height, so on a 100 km object it also takes faces 0.1 mm lower. | `select.blood:47` |
| 10 | Low | **"Did you mean" reads only the first 2,000 names,** so in larger scenes it misses the right name or suggests a wrong one. | `args.blood:103` |

Fault 1 has a small fix: when a run changed nothing, `commit` should take it back with `abort`, which restores the handle counters. I tried this in a copy: fault 1 was gone and 25 random sessions with temporary objects and restarts passed. Without it, 1 of 20 such sessions lost its project.

### Replies that say more than was checked

- `check` is described as looking for doubled vertices. They are counted, but never listed as a problem or reflected in `ok`. I found no way to make such a mesh, so this is only a wrong promise.
- `check` on an empty scene answers `ok: true` with 0 objects checked.
- `changed` lists only the parent when children move or stretch with it. The one sign is `objects_reevaluated`.
- A successful export has `status: "unchanged"`, which reads like a failure.
- Exporting a 5 mm step on a 100 km object writes 3.9 mm, with no warning. The help does say positions are rounded to 32 bits.
- Names are limited to 63 **bytes**, but the schema says `maxLength: 63`, which means characters. A name of 22 Chinese characters is refused. Names that cannot be seen, such as a zero-width space, are accepted.

## The test suite

12 planted faults, one at a time, each with a full run of `test.sh` (15-23 s). The unchanged copy passed.

| Caught (5) | Missed (7) |
|---|---|
| Turning a parent does not move its children | A vertex where surfaces only touch is no longer a fault |
| `all_sharing` changes only one object | Volume in the scene ignores scale |
| No limit on distance from the origin | Undo ignores `if_revision` |
| A taken-back run uses up handles | `next_offset` skips an object |
| Extrude walls get no tag | A failed journal write is not cut off again |
| | `normal:` accepts 10 degrees instead of 1 |
| | A -360 degree array is not a full circle |

My own Python model caught the two of these seven that I tried on it (scale and -360).

- No test is empty. The Blender comparison and the kill tests are real checks.
- `random_tests.blood` compares the engine with itself: both the list of living handles and the expected hashes are read from the engine. It never deletes an object made in the same run and skips runs that changed nothing, which hides fault 1.
- "1 object worked out again" (test 4) is the engine's own count.
- Failed writes are not tested at all. Paging past one page, `normal:` accuracy and scaled volumes are not either.
- In the README, "every confirmed run was kept" is true only for the runs that were tried.

## What held up

- **Extrude:** 2,800 random shapes (boxes, prisms, spheres; 1 to 5 extrudes with mixed selectors; 0.1 mm to 100 km), 3,381 extrudes applied. Rebuilt with Blender's own extrude and compared on counts, area, volume and positions. Six differed. I traced the one with different counts: rounding in my 32-bit Blender side, the engine was right. The other five look the same but were not traced. Another 14 extrudes, such as `top | left | right` on a box, were refused because some walls would have no area; Blender makes those walls. 68 results overlap themselves (fault 3), 4 of them truly crossing.
- **Undo, dry run, conflicts, reopening:** 63 sessions, about 24,000 steps, against an independent Python model of names, parents, positions, bounds, volumes and handles, with restarts and kills in between. No difference, as long as no run deleted its own new objects.
- **The automatic retry never applied a run twice:** 300 kills aimed at the inside of a run that must not be repeated. 115 were lost and reported, 185 saved and reported, 0 wrong. Fault 2 is the exception, and there it is the agent that repeats.
- **Export:** 880 objects in random hierarchies, mirrored and scaled unevenly, matched Blender within 0.000005 relative.
- **Limits:** 100,000 objects added in 0.14 s and undone in 0.07 s; a chain of 50,000 parents; a 4.2M-triangle mesh; a 2.5 GB export. The engine never crashed on its own.
- **Numbers and paths:** NaN, infinity, 1e308, 1e-400 and denormals are refused with clear errors. Of 40 file names (`..`, absolute paths, `NUL`, `COM1`, streams with `:`), none got outside the folder.
- **Damage:** changed bytes, a read-only journal, a locked progress file and a busy project are refused, and work resumes afterwards.
- **Compiler bug `f(v, g(mut v))`:** a scan of all calls found no such pattern in `src/` or `tests/`.

Slow but correct: undoing 50,000 children of one parent takes 1.8 s and grows with the square of the number; 10,000 moves at the end of a 50,000-link chain take 9.5 s.

## Part A: a fresh user builds a table (spike test 6)

**Passed.** Four legs, round top, checked, exported, one step undone. `compare_glb.py --topology` against the same table made in Blender: 5 objects, 0 mismatches. It took 14 tool calls after the handshake; 6 would have been enough. I had seen the test client, but not the engine's source, README or design.

Wrong turns:
1. **Legs above the table.** I attached the legs to the top but gave their positions in the scene. The parameter text does say "relative to its parent". The bounds in the reply showed the mistake, but `check` said `ok: true`. A warning would help.
2. **`undo` without a revision** is refused with "undo needs 'revision'" and no hint. It could name the current revision and the one before, or default to one step back.

Unclear: `status: "unchanged"` after an export; `stored_bytes: 0` after a move that was saved. Clear and useful: `describe_op`, the bounds in every reply, and `not_checked`.

## Not tested

- A really full disk, power failure, drives without hard links (exFAT, network). By reading, export without `overwrite` needs hard links and would fail there.
- Writing fails *and* cutting the journal back fails: by reading, a run reported as undone could come back after a restart.
- Symbolic links (needs admin rights), other systems, release builds, an engine that hangs, very long sessions, memory use.
- Part A is one attempt by one agent that knows 3D software, so it is weak evidence.
