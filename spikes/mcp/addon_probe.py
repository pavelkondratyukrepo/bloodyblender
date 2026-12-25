import bpy, bmesh, time, json
R = {}
def state(): return {o.name: [round(v, 4) for v in o.location] for o in bpy.data.objects}
s0 = state()
bpy.ops.ed.undo_push(message="txn")
bpy.data.objects["Cube"].location.x = 5
m = bpy.data.meshes.new("t"); o = bpy.data.objects.new("T", m); bpy.context.scene.collection.objects.link(o)
bpy.ops.ed.undo_push(message="txn end")
s1 = state()
try: R["undo"] = list(bpy.ops.ed.undo())
except Exception as e: R["undo_error"] = str(e)
s2 = state(); R["rollback_restored"] = s2 == s0; R["changed_in_between"] = s1 != s0
bpy.ops.mesh.primitive_grid_add(x_subdivisions=700, y_subdivisions=700)
me = bpy.context.object.data; R["faces"] = len(me.polygons)
t = time.perf_counter(); bm = bmesh.new(); bm.from_mesh(me); n = sum(not e.is_manifold for e in bm.edges); bm.free(); R["nonmanifold_check_ms"] = round((time.perf_counter() - t) * 1000); R["non_manifold"] = n
t = time.perf_counter(); bpy.ops.ed.undo_push(message="big"); R["undo_push_490k_ms"] = round((time.perf_counter() - t) * 1000)
print("RESULT", json.dumps(R))
