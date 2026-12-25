"""Plants known faults and checks that compare_glb.py catches each one, and accepts files that are truly equal.

blender --background --factory-startup --python-exit-code 1 --python test_compare.py
"""
import os, sys, tempfile
import bmesh, bpy
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from compare_glb import compare, exact_distance, load


def scene(edit=None, flat=False, export_uv=True):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mat = bpy.data.materials.new("Red")
    bpy.ops.mesh.primitive_cube_add(size=2, location=(1, 2, 3)); bpy.context.object.name = "Box"
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.5, location=(6, 0, 0))
    bpy.context.object.name = "Ball"
    for ob in bpy.context.scene.objects:
        ob.data.materials.append(mat)
        ob.data.shade_flat() if flat else ob.data.shade_smooth()
    if edit:
        edit(bpy.data.objects)
    path = os.path.join(tempfile.mkdtemp(), "t.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_texcoords=export_uv)
    return path


def mesh_edit(name, fn):
    def run(obs):
        bm = bmesh.new(); bm.from_mesh(obs[name].data); bm.faces.ensure_lookup_table(); bm.verts.ensure_lookup_table()
        fn(bm); bm.to_mesh(obs[name].data); bm.free()
    return run


def dent(bm):
    v = max(bm.verts, key=lambda v: v.co.x + v.co.y * 0.3); v.co *= 0.97


def hidden_inner(bm):
    bmesh.ops.create_cube(bm, size=0.5)


def new_material(obs):
    obs["Box"].data.materials[0] = bpy.data.materials.new("Blue")


FAULTS = {
    "moved 1 mm": lambda o: setattr(o["Box"], "location", (1.001, 2, 3)),
    "scaled 0.1%": lambda o: setattr(o["Ball"], "scale", (1.001,) * 3),
    "100x too small": lambda o: [setattr(x, "scale", (0.01,) * 3) for x in o],
    "object missing": lambda o: o.remove(o["Ball"]),
    "extra object": lambda o: bpy.ops.mesh.primitive_plane_add(),
    "renamed": lambda o: setattr(o["Box"], "name", "Crate"),
    "one face missing": mesh_edit("Ball", lambda bm: bmesh.ops.delete(bm, geom=[bm.faces[40]], context="FACES")),
    "one face flipped": mesh_edit("Ball", lambda bm: bm.faces[40].normal_flip()),
    "inside out": mesh_edit("Box", lambda bm: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])),
    "one vertex dented": mesh_edit("Ball", dent),
    "hidden inner part": mesh_edit("Box", hidden_inner),
    "wrong material": new_material,
    "meshes swapped": lambda o: (lambda a, b: (setattr(o["Box"], "data", b), setattr(o["Ball"], "data", a)))(o["Box"].data, o["Ball"].data),
}

good = load(scene())
failed = []
def expect(label, path, should_match, topology=False):
    bad = compare(good, load(path), 1e-4, topology)
    ok = (not bad) == should_match
    print("ok  " if ok else "FAIL", label, "->", sorted({b["what"] for b in bad}) or "match")
    if not ok:
        failed.append(label)

expect("same scene again", scene(), True, True)
expect("flat shading: same shape, more split vertices", scene(flat=True), True, True)
expect("triangulated: same shape", scene(mesh_edit("Box", lambda bm: bmesh.ops.triangulate(bm, faces=bm.faces[:]))), True, True)
expect("subdivided flat faces: same shape", scene(mesh_edit("Box", lambda bm: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True))), True)
expect("subdivided, topology required", scene(mesh_edit("Box", lambda bm: bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True))), False, True)
expect("UVs missing", scene(export_uv=False), False)
for label, edit in FAULTS.items():
    expect(label, scene(edit), False)

def long_thin(offset):
    """A 200 m building with 5 mm strips, far from the origin: the case that fooled 32-bit distances."""
    def run(obs):
        bpy.ops.mesh.primitive_cube_add(size=1, location=(310.3, -270.7, 9.1), rotation=(0, 0, 0.63))
        ob = bpy.context.object; ob.name = "Block"; ob.scale = (200, 60, 18)
        bm = bmesh.new(); bm.from_mesh(ob.data)
        for i in range(40):
            z = -0.45 + i * 0.022
            for zz in (z, z + 0.005 / 18):
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, zz), plane_no=(0, 0, 1))
        for v in bm.verts:
            if v.co.z > 0.2 and v.co.x > 0.4 and v.co.y > 0.4: v.co.x += offset / 200
        bm.to_mesh(ob.data); bm.free()
    return run

plain = good
good = load(scene(long_thin(0)))
expect("long thin strips far away: same shape", scene(long_thin(0)), True, True)
expect("long thin strips, corner moved 1 mm", scene(long_thin(0.001)), False)

def ground(lift):
    """A 5 km ground plane, where 32-bit centre points are off by more than the tolerance."""
    def run(obs):
        bpy.ops.mesh.primitive_circle_add(vertices=37, radius=2500.7, fill_type="NGON", location=(13.3, -7.7, lift), rotation=(0.01, 0.02, 0.3))
        bpy.context.object.name = "Ground"
    return run

good = load(scene(ground(0)))
expect("5 km ground: same shape", scene(ground(0)), True, True)
expect("5 km ground lifted 1 mm", scene(ground(0.001)), False)
good = plain

tri = np.array([[[0, 0, 0], [4, 0, 0], [0, 3, 0]]], dtype=float)
for p, want in (((1, 1, 2), 2), ((-3, -4, 0), 5), ((2, -1, 0), 1), ((4, 3, 0), 2.4), ((0, 0, 0), 0)):
    got = exact_distance(p, tri)
    if abs(got - want) > 1e-12:
        failed.append(f"distance {p}"); print("FAIL distance", p, got, want)
junk = os.path.join(tempfile.mkdtemp(), "junk.glb"); open(junk, "wb").write(b"not a glb")
try:
    load(junk); failed.append("junk file"); print("FAIL junk file accepted")
except Exception as e:
    print("ok   junk file ->", type(e).__name__)
print(f"RESULT {'FAIL ' + str(failed) if failed else 'PASS'}")
sys.exit(1 if failed else 0)
