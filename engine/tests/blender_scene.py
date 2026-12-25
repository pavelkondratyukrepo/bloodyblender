"""Builds in Blender, with Blender's own tools, the scene that blender_test.py builds in the engine.

blender --background --factory-startup --python-exit-code 1 --python blender_scene.py -- expected.glb
"""
import math
import sys

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector


def place(ob, name, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    ob.name = ob.data.name = name
    ob.location, ob.scale = loc, scale
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = [math.radians(a) for a in rot]
    ob.parent = bpy.data.objects[parent] if parent else None
    ob.matrix_parent_inverse = Matrix.Identity(4)
    while ob.data.uv_layers:  # the engine has no UVs yet
        ob.data.uv_layers.remove(ob.data.uv_layers[0])
    return ob


def cube(name, size=(2, 2, 2), **where):
    bpy.ops.mesh.primitive_cube_add(size=1)
    ob = bpy.context.object
    ob.data.transform(Matrix.Diagonal((*size, 1)))
    return place(ob, name, **where)


def cylinder(name, r, h, sides, **where):
    bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=r, depth=h)
    return place(bpy.context.object, name, **where)


def sphere(name, r, segments, rings, **where):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, radius=r)
    return place(bpy.context.object, name, **where)


def extrude(ob, pick, vec):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    faces = [f for f in bm.faces if pick(f)]
    assert faces
    made = bmesh.ops.extrude_face_region(bm, geom=faces)["geom"]
    bmesh.ops.translate(bm, vec=vec, verts=[v for v in made if isinstance(v, bmesh.types.BMVert)])
    bmesh.ops.delete(bm, geom=faces, context="FACES")
    bm.to_mesh(ob.data)
    bm.free()


def facing(*direction):
    d = Vector(direction)
    return lambda f: f.normal.dot(d) > 0.999


def ring(ob, turns, axis, center):
    """Linked copies turned about an axis through a point."""
    start = Matrix.LocRotScale(ob.location, ob.rotation_euler, ob.scale)
    to = Matrix.Translation(center)
    for i, deg in enumerate(turns, 1):
        copy = ob.copy()
        copy.name = f"{ob.name}.{i:03}"
        bpy.context.collection.objects.link(copy)
        copy.matrix_basis = to @ Matrix.Rotation(math.radians(deg), 4, axis) @ to.inverted() @ start


bpy.ops.wm.read_factory_settings(use_empty=True)
cube("box", (1, 2, 3), loc=(1, 2, 3), rot=(10, 20, 30))
cube("mirrored", (1, 2, 3), loc=(6, 0, 0), rot=(0, 0, 25), scale=(-1, 1, 2))
cylinder("drum", 2, 1, 64, loc=(0, 8, 0))
cylinder("five", 1, 2, 5, loc=(5, 8, 0))
cylinder("seven", 1.5, 0.5, 7, loc=(9, 8, 0), rot=(90, 0, 15), scale=(1, 2, 3))
cylinder("three", 1, 1, 3, loc=(13, 8, 0))
sphere("ball", 1, 32, 16, loc=(0, 14, 0))
sphere("odd ball", 0.7, 7, 5, loc=(4, 14, 0), rot=(33, -120, 270), scale=(1, 2, 0.5))
sphere("small ball", 0.01, 3, 3, loc=(8, 14, 0))

cube("arm", loc=(0, 20, 0), rot=(0, 30, 45), scale=(2, 1, 0.5))
cylinder("hand", 0.5, 1, 12, loc=(0, 0, 3), rot=(45, 0, 0), parent="arm")
sphere("finger", 0.3, 8, 6, loc=(1, 1, 1), scale=(-1, 1, 1), parent="hand")

ob = cube("tower", loc=(10, 20, 0))
extrude(ob, facing(0, 0, 1), (0, 0, 1.5))
extrude(ob, lambda f: f.normal.x > 0.999 and f.calc_center_median().z > 1, (0.75, 0, 0))
extrude(cube("corner", loc=(16, 20, 0)), lambda f: f.normal.x > 0.999 or f.normal.z > 0.999, Vector((1, 0, 1)).normalized() * 0.5)
extrude(cylinder("cap", 1, 1, 9, loc=(22, 20, 0)), facing(0, 0, 1), (0, 0, 2))

ring(cube("post", (0.2, 0.4, 2), loc=(4, 30, 0), rot=(0, 0, 10)), [72, 144, 216, 288], "Z", (0, 30, 0))
ring(cylinder("spoke", 0.1, 1, 6, loc=(20, 30, 3), scale=(1, 1, 2)), [45, 90], "X", (20, 30, 0))

bpy.context.view_layer.update()
path = sys.argv[sys.argv.index("--") + 1]
bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_apply=False)
