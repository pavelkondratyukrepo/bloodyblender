"""Judge sculta_pair_run.py results with checks/compare/compare_glb.py, original as the expected file.

blender --background --factory-startup -t 2 --python-exit-code 1 --python sculta_pair_judge.py -- OUT_DIR [--tol 0.0001]
Writes OUT_DIR/judged.json. Volumes are also checked against the exact value where cases.py has one.
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "compare"))
from compare_glb import compare, load

args = sys.argv[sys.argv.index("--") + 1:]
OUT, tol = args[0], float(args[args.index("--tol") + 1]) if "--tol" in args else 1e-4
count, rows = {}, json.load(open(OUT + "/runs.json", encoding="utf-8"))
for r in rows:
    e, a = r["orig"]["file"], r["port"]["file"]
    if e and a:
        E, A = load(e), load(a)
        bad = compare(E, A, tol, False)
        what = sorted({b["what"] for b in bad})
        r["result"] = "same" if not bad else "same shape, other material" if all("material" in w for w in what) else "differs"
        r["mismatches"] = bad
        def brief(m):
            return [{k: v[k] for k in ("verts", "tris", "volume", "area", "open_edges", "crowded_edges")} for v in m.values()]
        r["orig"]["measured"], r["port"]["measured"] = brief(E), brief(A)
        note = " ".join(what)
        if r["vol"]:
            for side, m in (("orig", E), ("port", A)):
                v = sum(o["volume"] for o in m.values())
                if abs(v - r["vol"]) > 1e-4 * max(1, abs(r["vol"])):
                    note += f" {side}-volume {v:.6f} expected {r['vol']:.6f}"
    else:
        r["result"] = "both refuse" if not e and not a else "only original builds" if e else "only port builds"
        note = (r["port"] if e else r["orig"])["msg"][-160:]
    count[r["result"]] = count.get(r["result"], 0) + 1
    print("J|", r["name"], "|", r["result"], "|", note.replace("\n", " "), flush=True)
print("TOTAL", count)
with open(OUT + "/judged.json", "w", encoding="utf-8", newline="\n") as f:
    json.dump(rows, f, indent=1)
