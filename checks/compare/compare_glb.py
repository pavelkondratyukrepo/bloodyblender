"""Compare two .glb files in Blender. Exit code 0 = match, 1 = mismatch or error.

blender --background --factory-startup --python-exit-code 1 --python compare_glb.py -- expected.glb actual.glb [--tol 0.0001] [--topology] [--json out.json]

Objects are paired by name and measured in world space, in metres. Vertices are merged by position first,
because .glb files split them at sharp edges and UV seams. --topology also requires equal vertex and triangle counts.
"""
import argparse, json, math, sys
import bmesh, bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if "FINISHED" not in bpy.ops.import_scene.gltf(filepath=path):
        raise RuntimeError(f"cannot import {path}")
    out = {}
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(ob.data)
        bm.transform(ob.matrix_world)
        if ob.matrix_world.determinant() < 0:
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        co = [v.co for v in bm.verts]
        lo = [min((c[i] for c in co), default=0.0) for i in range(3)]
        hi = [max((c[i] for c in co), default=0.0) for i in range(3)]
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=max(1e-6, 1e-6 * math.dist(lo, hi)))
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        bm.verts.ensure_lookup_table()
        out[ob.name] = {
            "min": lo, "max": hi, "verts": len(bm.verts), "tris": len(bm.faces),
            "area": sum(f.calc_area() for f in bm.faces), "volume": bm.calc_volume(signed=True),
            "open_edges": sum(len(e.link_faces) == 1 for e in bm.edges),
            "crowded_edges": sum(len(e.link_faces) > 2 for e in bm.edges),
            "winding_faults": sum(len(e.link_faces) == 2 and not e.is_contiguous for e in bm.edges),
            "uv_layers": len(ob.data.uv_layers),
            "materials": sorted({s.material.name if s.material else "" for s in ob.material_slots}),
            "_tris": np.array([[v.co[:] for v in f.verts] for f in bm.faces], dtype=np.float64).reshape(-1, 3, 3),
            "_tree": BVHTree.FromBMesh(bm) if bm.faces else None,
        }
        # Vertices plus triangle centres; the centres are averaged in 64-bit.
        out[ob.name]["_points"] = [tuple(v.co) for v in bm.verts] + [tuple(c) for c in out[ob.name]["_tris"].mean(axis=1)]
        bm.free()
    return out


def exact_distance(p, tris):
    """Distance from a point to the nearest triangle, in 64-bit."""
    p = np.array(p, dtype=np.float64)
    a, b, c = tris[:, 0], tris[:, 1], tris[:, 2]
    best = np.inf
    for s, e in ((a, b), (b, c), (c, a)):
        d = e - s
        t = np.clip(np.einsum("ij,ij->i", p - s, d) / np.maximum(np.einsum("ij,ij->i", d, d), 1e-300), 0, 1)
        best = min(best, np.linalg.norm(s + t[:, None] * d - p, axis=1).min())
    n = np.cross(b - a, c - a)
    nn = np.einsum("ij,ij->i", n, n)
    inside = nn > 0
    for s, e in ((a, b), (b, c), (c, a)):
        inside &= np.einsum("ij,ij->i", np.cross(e - s, p - s), n) >= 0
    if inside.any():
        best = min(best, (np.abs(np.einsum("ij,ij->i", p - a, n))[inside] / np.sqrt(nn[inside])).min())
    return float(best)


def farthest(points, other, tol):
    """Largest distance from points to the other surface; above tol it is a lower bound.

    Blender's BVH works in 32-bit and can be off by a centimetre on long thin triangles, always
    on the high side, so any point it puts beyond tol is measured again exactly.
    """
    if other["_tree"] is None:
        return math.inf if points else 0.0
    near = sorted(((other["_tree"].find_nearest(p)[3], i) for i, p in enumerate(points)), reverse=True)
    worst = 0.0
    for d, i in near:
        if d <= tol:
            return max(worst, d)
        worst = max(worst, exact_distance(points[i], other["_tris"]))
        if worst > tol:
            return worst
    return worst


def compare(exp, act, tol, topology):
    bad = []
    def fail(name, what, e, a):
        bad.append({"object": name, "what": what, "expected": e, "actual": a})
    if not exp:
        fail("", "expected file has meshes", "at least 1", 0)
    for name in sorted(exp.keys() - act.keys()):
        fail(name, "missing object", "present", "absent")
    for name in sorted(act.keys() - exp.keys()):
        fail(name, "unexpected object", "absent", "present")
    for name in sorted(exp.keys() & act.keys()):
        e, a = exp[name], act[name]
        size = math.dist(e["min"], e["max"])
        for k in ("min", "max"):
            if any(not abs(x - y) <= tol for x, y in zip(e[k], a[k])):
                fail(name, "bounds " + k, e[k], a[k])
        # Moving a surface by tol changes area by about size*tol and volume by about area*tol.
        if not abs(e["area"] - a["area"]) <= 4 * tol * size + 1e-5 * e["area"]:
            fail(name, "area", e["area"], a["area"])
        if e["open_edges"] == 0 and not abs(e["volume"] - a["volume"]) <= tol * e["area"] + 1e-5 * abs(e["volume"]):
            fail(name, "volume", e["volume"], a["volume"])
        keys = ["open_edges", "crowded_edges", "winding_faults", "uv_layers", "materials"]
        for k in keys + (["verts", "tris"] if topology else []):
            if e[k] != a[k]:
                fail(name, k, e[k], a[k])
        d = max(farthest(e["_points"], a, tol), farthest(a["_points"], e, tol))
        if not d <= tol:
            fail(name, "surface distance", f"<= {tol}", d)
    return bad


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("expected"); ap.add_argument("actual")
    ap.add_argument("--tol", type=float, default=1e-4)
    ap.add_argument("--topology", action="store_true"); ap.add_argument("--json")
    o = ap.parse_args(sys.argv[sys.argv.index("--") + 1:])
    exp, act = load(o.expected), load(o.actual)
    bad = compare(exp, act, o.tol, o.topology)
    if o.json:
        with open(o.json, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"objects": len(exp), "mismatches": bad}, f, indent=1)
    for b in bad[:40]:
        print("MISMATCH", json.dumps(b))
    print(f"RESULT {'FAIL' if bad else 'PASS'}: {len(exp)} expected objects, {len(bad)} mismatches")
    sys.exit(1 if bad else 0)
