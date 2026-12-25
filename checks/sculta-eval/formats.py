"""blender -b --python formats.py -- file... : import each file, print size, topology, UVs, materials, images, normals"""
import bpy,sys,bmesh
from mathutils import Vector
fs=sys.argv[sys.argv.index('--')+1:]
for f in fs:
    bpy.ops.wm.read_factory_settings(use_empty=True);e=f.rsplit('.',1)[1]
    try:
        {'glb':lambda:bpy.ops.import_scene.gltf(filepath=f),'fbx':lambda:bpy.ops.import_scene.fbx(filepath=f),'obj':lambda:bpy.ops.wm.obj_import(filepath=f,forward_axis='Y',up_axis='Z'),'stl':lambda:bpy.ops.wm.stl_import(filepath=f),'ply':lambda:bpy.ops.wm.ply_import(filepath=f),'usda':lambda:bpy.ops.wm.usd_import(filepath=f),'usdz':lambda:bpy.ops.wm.usd_import(filepath=f)}[e]()
    except Exception as x:print('F|',f.split('/')[-1],'FAILED',repr(x)[:200]);continue
    bpy.context.view_layer.update();M=[o for o in bpy.data.objects if o.type=='MESH'];P=[o.matrix_world@v.co for o in M for v in o.data.vertices];vol=nm=0
    for o in M:
        bm=bmesh.new();bm.from_mesh(o.data);bm.transform(o.matrix_world);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6);vol+=bm.calc_volume(signed=True);nm+=sum(len(x.link_faces)!=2 for x in bm.edges);bm.free()
    d=[round(max(p[i] for p in P)-min(p[i] for p in P),3) for i in range(3)]
    sm=sum(1 for o in M for l in o.data.loops if l.normal.dot(o.data.polygons[0].normal)>9);
    mats=[]
    for m in {s.material for o in M for s in o.material_slots if s.material}:
        b=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None) if m.node_tree else None
        mats.append((m.name,[round(x,2) for x in b.inputs['Base Color'].default_value[:3]],'tex' if b.inputs['Base Color'].links else '-','nrm' if b.inputs['Normal'].links else '-',round(b.inputs['Metallic'].default_value,2),round(b.inputs['Roughness'].default_value,2)) if b else m.name)
    print('F|',f.split('/')[-1],[o.name for o in M],'size',d,'vol',round(vol,3),'badedges',nm,'uv',[len(o.data.uv_layers) for o in M],'mats',mats,'parents',[o.parent and o.parent.name for o in M],'arm',len(bpy.data.armatures),'act',len(bpy.data.actions),'shape',len(bpy.data.shape_keys))
