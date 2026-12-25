"""Run cases.json in blood-blender and save CASE.blend for each. Then use compare_ops.py.

python run_port.py blood-blender.exe OUT_FOLDER [CASE...]

Our own code for testing lassejlv/blood-blender (commit 536c3f4, GPL-3.0). GPL-3.0-or-later.
"""
import json, os, subprocess, sys, time

here = os.path.dirname(os.path.abspath(__file__))
exe, out, wanted = sys.argv[1], os.path.abspath(sys.argv[2]).replace("\\", "/"), sys.argv[3:]
os.makedirs(out, exist_ok=True)
cases = json.load(open(os.environ.get("CASES") or os.path.join(here, "cases.json")))
for name in wanted or cases:
    path = f"{out}/{name}.blend"
    if os.path.exists(path):
        os.remove(path)
    steps = [{"op": "data.set", "args": {"on": s[1], "values": s[2]}} if s[0] == "set" else {"op": s[0], "args": s[1]} for s in cases[name]]
    steps.append({"op": "wm.save_as_mainfile", "args": {"filepath": path}})
    t = time.time()
    r = subprocess.run([exe, "script", "-"], input="\n".join(map(json.dumps, steps)), text=True, encoding="utf-8", capture_output=True, timeout=900)
    ok = r.returncode == 0 and os.path.exists(path)
    warnings = [l for l in r.stdout.splitlines() if l.startswith("warning")]
    print(f"{name}: {'saved' if ok else 'FAILED ' + str(r.returncode)} in {time.time() - t:.1f} s {warnings or ''} {'' if ok else r.stderr.strip()[-600:]}", flush=True)
