# 11. Review of the engine fixes

2026-12-25. Written by an agent that did not write the fixes. Branch `engine-fixes`, commit `1e35208`. Line numbers are on that branch.

**Read only. The engine was not built, tested or run, so no problem below has been reproduced.** The only tools used were `blood check` on a copy, which passed, and the compiler's own documentation.

## Verdict

**The fixes for the ten reported faults are mostly right, but do not merge yet: problem 1 can lock people out of projects saved by the previous version.** No data is destroyed by it, and the repair is small. Problems 2 and 3 weaken the promise that lost work is noticed and kept. The two riskiest parts, taking a run back and exact detection of crossing triangles, look sound.

1 high, 4 medium, 5 low.

## High

**1. Some projects saved by the previous version no longer open.** `args.blood:99-103`, reached during replay through `engine.blood:205`. Certain.
- The new rule for names also applies when the journal is replayed. The old engine allowed any character except control characters.
- Steps: with the old version, save a box named `a`, a no-break space (U+00A0), `b`. A wide space (U+3000), normal in Japanese text, does the same. Open the project with the new version. Replay stops at "'name' is not a valid name" and the whole project is refused. The message does not mention the journal or the record.
- `engine.blood:167` says a project stays readable when the engine becomes stricter. That holds for the final checks, not for reading the operations.
- Two rarer ways to the same result: `max:` and `min:` now pick fewer faces on huge objects (`select.blood:48`), so a saved extrude that hit fault 9 replays to another hash; and each stored mesh now counts 16 bytes more, while the 4 GiB limit is still enforced during replay (`world.blood:233`).
- Repair: skip the visible-character rule and the size limit while replaying, and decide what to do about the old `max:` rule.

## Medium

**2. A shortened journal can still go unnoticed, or be explained wrongly.** `journal.blood:161-174`, `server.blood:136`. Certain.
- The confirmed length is written only after a new run is saved, never after a successful open. It is therefore missing for a project from the old version, and out of date when the engine stopped after saving and the supervisor then told the agent "committed".
- Steps: start with `--crash=after_journal:1`, make one run (answered as committed), close, then shorten the journal. Without its last byte, the reply says "That run was never confirmed", which is false. Without the whole last line, nothing is said at all, which is fault 5 again.
- A run found this way is also reported as saved without being flushed again, so a power failure could still lose it.
- Repair: after a successful replay, flush the journal and record its length. Do not say "never confirmed" when no length is known.

**3. The rescued end of a journal can be overwritten.** `journal.blood:166-168`. Certain.
- The dropped bytes go to `journal.cut-N`, where N is the position, and an existing file of that name is emptied first.
- Steps: save 3 runs, remove the last byte, open the project (run 3 is now only in `journal.cut-N`). Let the engine stop halfway through writing the next run, which starts at the same N. The next open replaces the only copy of run 3, and the notice still points to that file.
- Repair: only create new files, adding a number when the name is taken.

**4. Replies about exports can be wrong after a crash.** `supervisor.blood:93`, `:96`, `:113`, `:128`. Certain from the code; the moment is short, so it will be rare.
- An export without scene changes is not in the journal. If the engine stops after moving the file and cannot start again, the reply is "Nothing from this request was saved", although the file was replaced. Line 113 says the same when another program changed the project meanwhile.
- If it stops after clearing its progress note, the request is sent again. Without `overwrite`, a good export is then answered with "already exists".
- If a run with an export was saved but the engine cannot start, the reply is "committed" and does not say that the file may not be in place.

**5. The most dangerous repair step has no test.** `server.blood:127`. Certain.
- When the file cannot be moved into place, the saved record is cut from the journal again. By reading, this is right. If that line were deleted, every test would still pass: `test_files` makes the move fail but looks only at the scene in memory and never opens the project again. The extra record would make the project unreadable after the next run.
- No test opens a journal written by the previous version, which is why problem 1 was missed.

## Low

**6. An empty file can be left under the export's name.** `journal.blood:361-363`. On disks without hard links, the name is first taken with an empty file. A crash before the rename leaves it there, and the restart then reports "already exists" and deletes the finished export. Certain by reading; needs such a disk.

**7. The output folder is not remembered.** `journal.blood:307`, `:380-390`. If the engine stops during an export and the project is next opened with another output folder, the temporary file stays behind for good. For a saved run the notice says the file is missing, or says nothing if the new folder has a file of that name. Certain.

**8. The "may be back after a restart" error can name the wrong run.** `journal.blood:199`, `:236`. If the leftover line of run A still cannot be removed when run B is tried, B gets the message, although B was never written and A is the one that may return. Certain.

**9. The old and new versions do not lock each other out.** `journal.blood:113`. The old one locks the file `lock`, the new one a byte of the journal. With both open, the old one can write over the new one's records. Only matters while both are in use. Certain.

**10. A saved run whose reply cannot be delivered leaves no notice.** `server.blood:277` clears the note before the reply is sent. If the supervisor is gone by then, the next session hears nothing, though `history` does list the run. This was so before the fixes. Certain.

## Weak tests

- `short_journal` writes the whole line and then pretends to fail. A write that really stops halfway, or a failed flush, is not imitated.
- `test_saved_but_stuck` damages the journal to stop the restart. The case from report 10, a second server taking the project, is only in `attack.py`, which has not been run on this code.
- "every pair of triangles is looked at" asks only for more than zero hits. Two overlapping boxes give many, so missing some pairs would pass. Comparing with a plain loop over all pairs would settle it.

## What looks sound, and why

- **Fault 1.** Each way out of a run leads to `World.abort`: a failed operation, a failed check, a dry run, a failed write, a failed move, and a run or undo that changes nothing. It restores objects, generations, names, free slots and the mesh store. Slots added by the run stay as empty ones, but the next handle comes out the same. Only the order in which children are listed can differ.
- **Fault 2, sending again.** A request is repeated only after the new engine holds the lock, has read the whole journal and did not find it there. The old process is ended first. I found no way to apply a run twice.
- **Fault 4.** The order is: temporary file, journal, move, reply. After each step, a crash leaves either the old file and no run, or a saved run whose file the restart moves into place (except 6 and 7).
- **Fault 7.** The lock is on the journal itself, and its identity and length are checked before each write and its identity again after.
- **Fault 3.** The formulas and error limits match Shewchuk's published ones. Touching, coplanar, shared-edge and shared-corner cases each follow from a short argument that I checked. The exact sums use floating-point parts, not integers, so they cannot overflow and stop the engine; sizes allowed here are also far from underflow. The search tree covers every pair once.
- **Good tests:** the random sessions against a separate model, the whole-number check of the side test, and the grid check of self-intersection do not take their answers from the engine.

## What to run first, once the program is allowed again

1. All of `engine/test.sh`, then `attack.py` with all faults, on a release build too.
2. Open projects made with the previous version, including names with U+00A0 and U+3000 (problem 1).
3. A failed move after saving, then one more run, then open again (problem 5).
4. The steps of problems 2 and 3, then kills between saving, moving and replying, with a second server waiting (problem 4).
5. Export to a disk without hard links, and a really full disk.
