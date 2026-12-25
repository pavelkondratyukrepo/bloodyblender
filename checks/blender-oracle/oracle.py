import bpy,sys,time,hashlib,json,struct,array,os
tag=sys.argv[-1]; res={}
def h(me):
    c=array.array('f',[0.0])*(3*len(me.vertices)); me.vertices.foreach_get('co',c)
    i=array.array('i',[0])*len(me.loops); me.loops.foreach_get('vertex_index',i)
    return hashlib.md5(c.tobytes()+i.tobytes()).hexdigest()[:10],len(me.vertices),len(me.polygons)
def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_monkey_add(); o=bpy.context.object
    bpy.ops.mesh.primitive_cube_add(size=1.2,location=(.3,.2,.1)); c=bpy.context.object
    bpy.context.view_layer.objects.active=o; return o,c
skip=[]; t0=time.time(); n=0
types=[i.identifier for i in bpy.types.Modifier.bl_rna.properties['type'].enum_items if not i.identifier.startswith(('GREASE','LINEART'))]
for T in types:
    o,c=fresh()
    try: m=o.modifiers.new('m',T)
    except Exception as e: skip.append(T); continue
    if m is None: skip.append(T); continue
    for a in ('object','target'):
        if hasattr(m,a):
            try: setattr(m,a,c)
            except Exception: pass
    if T=='DECIMATE': m.ratio=.3
    if T=='DISPLACE': m.strength=.2
    if T=='REMESH': m.mode='VOXEL'; m.voxel_size=.1
    dg=bpy.context.evaluated_depsgraph_get(); dg.update()
    try: me=o.evaluated_get(dg).to_mesh(); res['mod.'+T]=h(me); n+=1
    except Exception as e: res['mod.'+T]='ERR '+str(e)[:60]
res['_mod_secs']=round(time.time()-t0,2); res['_mods']=n; res['_skip']=skip
# uv
for name,kw in (('smart_project',{}),('unwrap',{})):
    o,c=fresh(); bpy.ops.object.select_all(action='DESELECT'); o.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    try:
        getattr(bpy.ops.uv,name)(**kw); bpy.ops.object.mode_set(mode='OBJECT')
        u=array.array('f',[0.0])*(2*len(o.data.loops)); o.data.uv_layers.active.uv.foreach_get('vector',u); res['uv.'+name]=hashlib.md5(u.tobytes()).hexdigest()[:10]
    except Exception as e: res['uv.'+name]='ERR '+str(e)[:100]
# throughput of repeat evaluation
o,c=fresh(); m=o.modifiers.new('b','BEVEL'); t=time.time()
for k in range(200):
    m.width=.001+k*1e-4; dg=bpy.context.evaluated_depsgraph_get(); o.evaluated_get(dg).to_mesh()
res['_bevel_evals_per_s']=round(200/(time.time()-t))
# glb
o,c=fresh(); t=time.time(); bpy.ops.export_scene.gltf(filepath=os.path.abspath(tag+'.glb')); res['_glb_s']=round(time.time()-t,2); res['glb']=hashlib.md5(open(tag+'.glb','rb').read()).hexdigest()[:10]
# renders
def render(engine,samples=8):
    o,c=fresh(); s=bpy.context.scene
    bpy.ops.object.light_add(type='SUN',rotation=(.6,.3,0)); bpy.ops.object.camera_add(location=(0,-5,1),rotation=(1.4,0,0)); s.camera=bpy.context.object
    s.render.engine=engine; s.render.resolution_x=s.render.resolution_y=128; s.render.image_settings.file_format='PNG'
    if engine=='CYCLES': s.cycles.samples=samples; s.cycles.device='CPU'; s.cycles.use_denoising=False
    s.render.filepath=os.path.abspath(tag+engine+'.png'); t=time.time(); bpy.ops.render.render(write_still=True)
    im=bpy.data.images.load(s.render.filepath); return hashlib.md5(array.array('f',im.pixels).tobytes()).hexdigest()[:10],round(time.time()-t,2)
engs=[i.identifier for i in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items]; res['_engines']=engs
for e in ('CYCLES','BLENDER_EEVEE','BLENDER_WORKBENCH'):
    try: a=render(e); res['img.'+e]=a[0]; res['_t_'+e]=a[1]
    except Exception as x: res['img.'+e]='ERR '+str(x)[:150]
# polls in background
o,c=fresh(); ok=tot=0; per={}
for mode in ('OBJECT','EDIT'):
    bpy.ops.object.mode_set(mode=mode)
    for md in dir(bpy.ops):
        for op in dir(getattr(bpy.ops,md)):
            try: p=getattr(getattr(bpy.ops,md),op).poll()
            except Exception: p=False
            per[md+'.'+op]=per.get(md+'.'+op,False) or p
res['_poll_ok']=sum(per.values()); res['_poll_total']=len(per)
from collections import Counter
bad=Counter(k.split('.')[0] for k,v in per.items() if not v); good=Counter(k.split('.')[0] for k,v in per.items() if v)
res['_poll_by']={m:[good[m],bad[m]] for m in ('mesh','uv','object','armature','pose','sculpt','node','sequencer','anim','wm','transform','view3d')}
json.dump(res,open(tag+'.json','w'),indent=1)
