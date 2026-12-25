"""Blender: build test input files (good and bad meshes) for Sculta. blender -b --factory-startup --python mkinputs.py -- OUTDIR"""
import bpy,bmesh,sys,math,os
from mathutils import Matrix
O=sys.argv[-1]
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
def obj(name,v,f):
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],f);me.update();o=bpy.data.objects.new(name,me);bpy.context.collection.objects.link(o);return o
def out(n,**k):
    bpy.ops.export_scene.gltf(filepath=f'{O}/{n}.glb',export_format='GLB',**k)
    bpy.ops.wm.obj_export(filepath=f'{O}/{n}.obj',forward_axis='Y',up_axis='Z')
CV=[(x,y,z) for z in(-1,1) for y in(-1,1) for x in(-1,1)]
CF=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
clear();obj('open_box',CV,CF[:1]+CF[2:]);out('open_box')
clear();obj('flipped',CV,[tuple(reversed(f)) for f in CF]);out('flipped')
clear();obj('one_flipped',CV,[tuple(reversed(CF[0]))]+CF[1:]);out('one_flipped')
clear();v=CV+[(x+2,y+2,z) for x,y,z in CV];obj('edge_touch',[*v],CF+[tuple(i+8 for i in f) for f in CF]);
bm=bmesh.new();bm.from_mesh(bpy.data.meshes['edge_touch']);bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5);bm.to_mesh(bpy.data.meshes['edge_touch']);out('edge_touch')
clear();obj('fin',CV+[(0,-1,3),(0,1,3)],CF+[(4,5,8),(4,6,9,8)]);out('fin')
clear();obj('overlap_shells',CV+[(x+1,y+.5,z+.3) for x,y,z in CV],CF+[tuple(i+8 for i in f) for f in CF]);out('overlap_shells')
clear();obj('dups',CV+CV+[(1,1,1),(1,1,1)],CF+[tuple(i+8 for i in f) for f in CF[:2]]+[(7,16,17)]);out('dups')
# game asset: UVs, 2 materials + texture + normal map, hierarchy with rotation/scale, custom normals
clear()
def img(n,c):
    i=bpy.data.images.new(n,8,8);i.pixels=[*c,1]*64;i.pack();return i
bpy.ops.mesh.primitive_cube_add(size=2);p=bpy.context.object;p.name='parent';p.rotation_euler=(0.3,0.4,0.5);p.scale=(1,2,1.5);p.location=(3,1,2)
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12,radius=1);c=bpy.context.object;c.name='child';c.parent=p;c.location=(0,0,2)
for f in c.data.polygons:f.use_smooth=True
for o,n,col in((p,'mA',(.8,.1,.1)),(c,'mB',(.1,.2,.9))):
    m=bpy.data.materials.new(n);m.use_nodes=True;b=m.node_tree.nodes['Principled BSDF'];b.inputs['Roughness'].default_value=.3;b.inputs['Metallic'].default_value=.7
    t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=img(n+'_col',col);m.node_tree.links.new(t.outputs[0],b.inputs['Base Color'])
    t=m.node_tree.nodes.new('ShaderNodeTexImage');t.image=img(n+'_nrm',(.5,.5,1));t.image.colorspace_settings.name='Non-Color';nm=m.node_tree.nodes.new('ShaderNodeNormalMap');m.node_tree.links.new(t.outputs[0],nm.inputs[1]);m.node_tree.links.new(nm.outputs[0],b.inputs['Normal'])
    o.data.materials.append(m)
out('asset');bpy.ops.export_scene.fbx(filepath=f'{O}/asset.fbx');bpy.ops.wm.usd_export(filepath=f'{O}/asset.usda')
# skinned + shapekey + action
clear();bpy.ops.mesh.primitive_cylinder_add(vertices=16,radius=.3,depth=2);c=bpy.context.object
c.shape_key_add(name='Basis');k=c.shape_key_add(name='fat')
for d in k.data:d.co=d.co*1.3
bpy.ops.object.armature_add(location=(0,0,-1));a=bpy.context.object;c.parent=a;c.matrix_parent_inverse=a.matrix_world.inverted();m=c.modifiers.new('A','ARMATURE');m.object=a
g=c.vertex_groups.new(name='Bone');g.add(range(len(c.data.vertices)),1,'REPLACE')
pb=a.pose.bones[0];pb.rotation_mode='XYZ';pb.keyframe_insert('rotation_euler',frame=1);pb.rotation_euler=(1,0,0);pb.keyframe_insert('rotation_euler',frame=20)
out('skinned')
# dense
for n,sg,rn in(('ico6',None,6),('ico8',None,8)):
    clear();bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=rn,radius=1);o=bpy.context.object
    if n=='ico8':
        for v in o.data.vertices:
            x,y,z=v.co;v.co*=1+.05*math.sin(9*x)*math.sin(9*y)*math.sin(9*z)
    print(n,len(o.data.polygons));out(n);bpy.ops.wm.stl_export(filepath=f'{O}/{n}.stl');bpy.ops.export_scene.fbx(filepath=f'{O}/{n}.fbx')
