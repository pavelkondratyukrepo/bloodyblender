"""Run the sculta-eval cases through original Sculta and sculta-blood, for sculta_pair_judge.py.

python sculta_pair_run.py SCULTA_EXE SCULTA_BLOOD_EXE IN_DIR OUT_DIR
IN_DIR is the output of checks/sculta-eval/mkinputs.py. Strict mode only. Writes OUT_DIR/runs.json.
"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "sculta-eval"))
from cases import C

ORIG, PORT, IN, OUT = (os.path.abspath(p) for p in sys.argv[1:5])
IN = IN.replace("\\", "/")


def run(exe, code, out, extra):
    if os.path.exists(out):
        os.remove(out)
    t = time.perf_counter()
    try:
        p = subprocess.run([exe, "eval", "--json", *extra, "--out", out, "-"], input=code.replace("IN/", IN + "/").encode(),
                           capture_output=True, timeout=100, cwd=OUT)
        rc, so, se = p.returncode, p.stdout.decode(errors="replace"), p.stderr.decode(errors="replace")
    except subprocess.TimeoutExpired:
        rc, so, se = "timeout", "", ""
    r = {"rc": rc, "ms": round((time.perf_counter() - t) * 1000, 1), "msg": (se or so).strip()[-300:] if rc else ""}
    try:
        r["warnings"] = json.loads(so).get("warnings")
    except ValueError:
        pass
    r["file"] = out if rc == 0 and os.path.exists(out) else None
    return r


rows = []
for c in C:
    row = {"name": c["name"], "vol": c["vol"],
           "orig": run(ORIG, c["code"], f"{OUT}/{c['name']}.orig.glb", []),
           "port": run(PORT, c["code"], f"{OUT}/{c['name']}.port.glb", ["--allow-import-dir", IN])}
    rows.append(row)
    print(row["name"], row["orig"]["rc"], row["port"]["rc"], row["port"]["msg"][:160], flush=True)
with open(OUT + "/runs.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(rows, f, indent=1)
