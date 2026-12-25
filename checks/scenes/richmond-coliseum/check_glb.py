"""Re-import the exported .glb in a clean Blender and compare it with stats.json.

  blender --background --factory-startup -t 2 --python-exit-code 1 --python check_glb.py [-- <folder>]

Compared per object: triangle count, bounding box, surface area, volume, materials, and (after welding the
vertices that glTF splits for normals) the vertex count and open edges. Writes glb_check.json.
"""
import json
import os
import sys

import bmesh
import bpy
from mathutils import Vector

BBOX_TOL = 0.002        # metres
RELATIVE_TOL = 1e-4     # area and volume
WELD = 1e-5             # metres

folder = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "reference")
with open(os.path.join(folder, "stats.json"), encoding="utf-8") as fh:
    stats = json.load(fh)
for obj in list(bpy.data.objects):
    bpy.data.objects.remove(obj)
bpy.ops.import_scene.gltf(filepath=os.path.join(folder, "richmond-coliseum.glb"))
bpy.context.view_layer.update()

found = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
problems, welded, notes, worst = [], {}, [], {"bbox_m": 0.0, "area_rel": 0.0, "volume_rel": 0.0}
for name in sorted(set(stats["objects"]) ^ set(found)):
    problems.append(f"{name}: present in only one of stats.json and the .glb")
for name in sorted(set(stats["objects"]) & set(found)):
    want, obj = stats["objects"][name], found[name]
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.transform(obj.matrix_world)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    if tris != want["triangles"]:
        problems.append(f"{name}: {tris} triangles, expected {want['triangles']}")
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]
    hi = [max(v.co[i] for v in bm.verts) for i in range(3)]
    off = max(abs(a - b) for a, b in zip(lo + hi, want["bbox_min"] + want["bbox_max"]))
    area = sum(f.calc_area() for f in bm.faces)
    d_area = abs(area - want["surface_area"]) / want["surface_area"]
    worst["bbox_m"], worst["area_rel"] = max(worst["bbox_m"], off), max(worst["area_rel"], d_area)
    if off > BBOX_TOL:
        problems.append(f"{name}: bounding box off by {off:.5f} m")
    if d_area > RELATIVE_TOL:
        problems.append(f"{name}: surface area off by {d_area:.2e}")
    if [m.name for m in obj.data.materials] != want["materials"]:
        problems.append(f"{name}: materials {[m.name for m in obj.data.materials]}, expected {want['materials']}")
    # Measure volume about the object's own centre: float32 loses digits far from the origin.
    centre = (Vector(lo) + Vector(hi)) / 2
    bmesh.ops.translate(bm, verts=bm.verts, vec=-centre)
    volume = bm.calc_volume(signed=True)
    d_vol = abs(volume - want["volume"]) / abs(want["volume"])
    worst["volume_rel"] = max(worst["volume_rel"], d_vol)
    if d_vol > RELATIVE_TOL * 10:
        problems.append(f"{name}: volume {volume:.4f}, expected {want['volume']}")
    if obj.data.name not in welded:
        before = len(bm.verts)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=WELD)
        open_edges = sum(1 for e in bm.edges if not e.is_manifold)
        welded[obj.data.name] = [before, len(bm.verts), open_edges]
        if len(bm.verts) != want["vertices"] or open_edges:
            notes.append(f"{obj.data.name}: {before} imported, {len(bm.verts)} welded, "
                         f"{want['vertices']} original vertices, {open_edges} non-manifold edges after welding")
    bm.free()

report = {"objects_compared": len(found), "meshes": len(welded), "worst": worst,
          "problems": problems, "weld_notes": notes}
with open(os.path.join(folder, "glb_check.json"), "w", encoding="utf-8", newline="\n") as fh:
    json.dump(report, fh, indent=1)
    fh.write("\n")
print("GLB", "MISMATCH" if problems else "OK", json.dumps(report["worst"]), len(problems), "problems", len(notes), "weld notes")
for line in problems[:15] + notes[:15]:
    print("  ", line)
sys.exit(1 if problems else 0)
