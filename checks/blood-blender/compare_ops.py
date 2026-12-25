"""Run cases.json in Blender and compare with the .blend files that blood-blender saved for the same steps.

blender --background --factory-startup -t 2 --python compare_ops.py -- PORT_FOLDER [CASE...]

CASES=other.json picks another list of cases. First run run_port.py, which writes PORT_FOLDER/CASE.blend. A case matches when every mesh has the same
vertices, edges and faces within 1e-5 (and the same UVs); "order" says whether the numbering is the same too.
Our own code for testing lassejlv/blood-blender (commit 536c3f4, GPL-3.0). GPL-3.0-or-later.
"""
import json, os, sys
from collections import Counter
import bpy
import numpy as np
from mathutils.kdtree import KDTree

TOL = 1e-5
here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]
folder, wanted = args[0], args[1:]
cases = json.load(open(os.environ.get("CASES") or os.path.join(here, "cases.json")))


def value(v):
    return bpy.data.objects[v] if isinstance(v, str) and v in bpy.data.objects else v


def run(steps):
    for step in steps:
        if step[0] == "set":
            block = bpy.data.objects[step[1]]
            for path, v in step[2].items():
                head, _, tail = path.rpartition(".")
                setattr(block.path_resolve(head) if head else block, tail, value(v))
            continue
        name, props = step
        if name == "data.select":
            for o in bpy.context.view_layer.objects:
                o.select_set(o.name in props["names"])
            bpy.context.view_layer.objects.active = bpy.data.objects[props["names"][-1]]
            continue
        a, b = name.split(".")
        r = getattr(getattr(bpy.ops, a), b)(**props)
        if "FINISHED" not in r:
            raise RuntimeError(f"{name}: {r}")


def meshes():
    out = {}
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        m = o.data
        co = np.empty(len(m.vertices) * 3, dtype=np.float32)
        m.vertices.foreach_get("co", co)
        mat = np.array(o.matrix_world)
        co = co.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
        uv = None
        if m.uv_layers.active:
            uv = np.empty(len(m.loops) * 2, dtype=np.float32)
            m.uv_layers.active.uv.foreach_get("vector", uv)
            uv = uv.reshape(-1, 2)
        out[o.name] = dict(co=co, edges=[tuple(sorted(e.vertices)) for e in m.edges], faces=[tuple(p.vertices) for p in m.polygons],
                           starts=[p.loop_start for p in m.polygons], uv=uv, layers=len(m.uv_layers), smooth=[p.use_smooth for p in m.polygons])
    return out


def turn(f):
    i = f.index(min(f))
    return f[i:] + f[:i]


def compare(a, b):
    """a is Blender, b the port."""
    counts = [(len(x["co"]), len(x["edges"]), len(x["faces"])) for x in (a, b)]
    if counts[0] != counts[1]:
        return f"counts differ: Blender {counts[0]}, port {counts[1]}{shape(a, b)}", None
    n = len(a["co"])
    direct = float(np.abs(a["co"] - b["co"]).max()) if n else 0.0
    same = direct <= TOL and a["edges"] == b["edges"] and a["faces"] == b["faces"]
    if same:
        to, far = list(range(n)), direct
    else:
        tree = KDTree(n)
        for i, v in enumerate(b["co"]):
            tree.insert(v, i)
        tree.balance()
        found = [tree.find(v) for v in a["co"]]
        to, far = [f[1] for f in found], max(f[2] for f in found)
        if far <= TOL and len(set(to)) != n:
            return places(a, b, to, [tree.find(v)[1] for v in b["co"]])
        if far > TOL:
            return f"vertices differ by up to {far:.3g}{shape(a, b)}", None
        if {tuple(sorted((to[x], to[y]))) for x, y in a["edges"]} != set(b["edges"]):
            return "edges differ", None
        if {turn(tuple(to[v] for v in f)) for f in a["faces"]} != {turn(f) for f in b["faces"]}:
            return "faces differ", None
    note = f"max distance {far:.2g}"
    if a["layers"] != b["layers"]:
        return f"UV layers: Blender {a['layers']}, port {b['layers']}", None
    if a["uv"] is not None:
        def corners(m, map_):
            return {(turn(tuple(map_[v] for v in f)), map_[v]): m["uv"][s + i] for f, s in zip(m["faces"], m["starts"]) for i, v in enumerate(f)}
        ua, ub = corners(a, to), corners(b, range(n))
        d = max(float(np.abs(ua[k] - ub[k]).max()) for k in ua)
        note += f", UV {d:.2g}"
        if d > 1e-4:
            la, lb = sides(a, to), sides(b, range(n))
            la, lb = la / la.sum(), lb / lb.sum()
            return f"UVs differ by up to {d:.3g}; lengths of UV edges, as shares of the total, differ by {np.abs(la - lb).max() / la.mean():.2g} of an average edge", None
    return None, ("same order, " if same else "other order, ") + note


def places(a, b, to, own):
    """Some vertices share a place, so compare edges and faces by place. UVs are not compared then."""
    for what, key in (("vertices", None), ("edges", lambda e, m: tuple(sorted(m[v] for v in e))), ("faces", lambda f, m: turn(tuple(m[v] for v in f)))):
        x, y = (Counter(m if key is None else [key(i, m) for i in d[what]]) for d, m in ((a, to), (b, own)))
        if x != y:
            return f"{what} differ: {sum((x - y).values())} of {sum(x.values())} (by place)", None
    return None, "same by place, UVs not compared"


def sides(m, map_):
    """The length of every face side in UV space, in an order both meshes share. Moving or turning islands keeps it."""
    out = {}
    for f, s in zip(m["faces"], m["starts"]):
        g, uv = [map_[v] for v in f], m["uv"][s:s + len(f)]
        for i in range(len(f)):
            out[turn(tuple(g)), g[i]] = float(np.linalg.norm(uv[i] - uv[(i + 1) % len(f)]))
    return np.array([out[k] for k in sorted(out)])


def shape(a, b):
    ta = KDTree(len(b["co"]))
    for i, v in enumerate(b["co"]):
        ta.insert(v, i)
    ta.balance()
    return f"; farthest Blender vertex from a port vertex {max(ta.find(v)[2] for v in a['co']):.3g}" if len(a["co"]) and len(b["co"]) else ""


good = 0
names = wanted or list(cases)
for name in names:
    path = os.path.join(folder, name + ".blend")
    try:
        bpy.ops.wm.read_factory_settings()
        run(cases[name])
        want = meshes()
        if not os.path.exists(path):
            print(f"RESULT {name}: NO FILE from the port")
            continue
        bpy.ops.wm.open_mainfile(filepath=path)
        got = meshes()
    except Exception as e:
        print(f"RESULT {name}: ERROR {e}")
        continue
    if set(want) != set(got):
        print(f"RESULT {name}: MISMATCH objects {sorted(want)} against {sorted(got)}")
        continue
    bad, notes = [], []
    for k in want:
        why, note = compare(want[k], got[k])
        (bad if why else notes).append(f"{k}: {why or note}")
    good += not bad
    print(f"RESULT {name}: {'MISMATCH ' + '; '.join(bad) if bad else 'MATCH ' + '; '.join(notes)}")
print(f"RESULT total: {good} of {len(names)} match")
