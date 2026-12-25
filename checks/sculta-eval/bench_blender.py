"""blender -b --factory-startup --python bench_blender.py -- IN.glb OUT_DIR : times the same steps as bench.py inside one Blender process"""
import bpy,sys,time
I,O=sys.argv[-2:];T=time.perf_counter;bpy.ops.wm.read_factory_settings(use_empty=True)
def step(n,f):
    t=T();f();print('T|',n,round((T()-t)*1000),flush=True)
def ap(t,**k):
    o=bpy.data.objects[0];bpy.context.view_layer.objects.active=o;m=o.modifiers.new('m',t)
    for a,b in k.items():setattr(m,a,b)
    bpy.ops.object.modifier_apply(modifier='m')
step('import',lambda:bpy.ops.import_scene.gltf(filepath=I))
o=bpy.data.objects[0];me=o.data.copy()
step('export',lambda:bpy.ops.export_scene.gltf(filepath=O+'/bb.glb',export_format='GLB'))
step('decimate 0.1',lambda:ap('DECIMATE',ratio=.1));o.data=me.copy()
bpy.ops.mesh.primitive_cube_add(size=1,location=(1,0,0));c=bpy.context.object
o=bpy.data.objects['big']
def bo(s):
    bpy.context.view_layer.objects.active=o;m=o.modifiers.new('m','BOOLEAN');m.object=c;m.operation='DIFFERENCE';m.solver=s;bpy.ops.object.modifier_apply(modifier='m')
step('boolean manifold',lambda:bo('MANIFOLD'))  # EXACT did not finish in the time allowed, so it is left out
