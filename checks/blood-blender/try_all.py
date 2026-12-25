"""Run every operator of blood-blender with its default arguments on the default cube, once in object mode and
once in edit mode, each in a process of its own, and count what happens. Exit code 101 is a crash (a Blood trap).

python try_all.py blood-blender.exe [OUT.json]

Our own code for testing lassejlv/blood-blender (commit 536c3f4, GPL-3.0). GPL-3.0-or-later.
"""
import collections, json, subprocess, sys

exe = sys.argv[1]
ops = [l.split(" - ")[0] for l in subprocess.run([exe, "find"], capture_output=True, text=True, encoding="utf-8").stdout.splitlines() if " - " in l]
skip = {"wm.save_mainfile", "wm.save_as_mainfile"}
start = {"object": [], "edit": [{"op": "object.mode_set", "args": {"mode": "EDIT"}}, {"op": "mesh.select_all", "args": {"action": "SELECT"}}]}
seen = {}
for mode, before in start.items():
    for op in ops:
        if op in skip:
            continue
        steps = "\n".join(map(json.dumps, before + [{"op": op}, {"tool": "check"}]))
        try:
            r = subprocess.run([exe, "script", "-"], input=steps, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        except subprocess.TimeoutExpired:
            seen[mode, op] = ("timeout", "")
            continue
        if r.returncode == 0:
            broken = [l for l in r.stdout.splitlines() if "broken" in l]
            seen[mode, op] = ("broken mesh", broken[0]) if broken else ("ran", "")
        else:
            seen[mode, op] = ("refused" if r.returncode == 1 else f"CRASH {r.returncode}", r.stderr.strip()[-300:])
for mode in start:
    print(mode, dict(collections.Counter(v[0] for (m, _), v in seen.items() if m == mode)))
for (mode, op), (what, why) in seen.items():
    if what not in ("ran", "refused"):
        print(f"{mode} {op}: {what}: {why}")
if len(sys.argv) > 2:
    json.dump([[m, o, *v] for (m, o), v in seen.items()], open(sys.argv[2], "w"), indent=0)
