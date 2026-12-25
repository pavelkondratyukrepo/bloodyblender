"""blender -b --factory-startup --python judge.py -- OUT_DIR : reads results.json, imports each Sculta result (GLB and OBJ),
measures it, runs the same operation in Blender on the same input, writes judged.json"""
import bpy,bmesh,sys,json,math,os,time
import numpy as np
from mathutils.bvhtree import BVHTree
from mathutils import Vector
O=sys.argv[sys.argv.index('--')+1]
def clear():
    for o in list(bpy.data.objects):bpy.data.objects.remove(o)
    for m in list(bpy.data.meshes):bpy.data.meshes.remove(m)
def imp(p):
    old=set(bpy.data.objects)
    if p.endswith('.glb'):bpy.ops.import_scene.gltf(filepath=p)
    else:bpy.ops.wm.obj_import(filepath=p,forward_axis='Y',up_axis='Z')
    n=[o for o in bpy.data.objects if o not in old and o.type=='MESH']
    bpy.context.view_layer.update();return n
def uvstats(me):
    if not me.uv_layers:return None
    me.calc_loop_triangles();n=len(me.loop_triangles)
    uv=np.zeros(len(me.loops)*2,np.float32);me.uv_layers.active.data.foreach_get('uv',uv);uv=uv.reshape(-1,2)
    lt=np.zeros(n*3,np.int32);me.loop_triangles.foreach_get('loops',lt);T=uv[lt.reshape(-1,3)].astype(float)
    a=((T[:,1,0]-T[:,0,0])*(T[:,2,1]-T[:,0,1])-(T[:,2,0]-T[:,0,0])*(T[:,1,1]-T[:,0,1]))/2
    N=1024;g=np.zeros((N,N),np.int32);y0=x0=0
    for t in T:                       # count sample centres strictly inside each triangle
        P=t*N;lo=np.maximum(np.floor(P.min(0)).astype(int),0);hi=np.minimum(np.ceil(P.max(0)).astype(int),N)
        if (hi<=lo).any():continue
        X,Y=np.meshgrid(np.arange(lo[0],hi[0])+.5,np.arange(lo[1],hi[1])+.5)
        def e(p,q):return (q[0]-p[0])*(Y-p[1])-(q[1]-p[1])*(X-p[0])
        d=[e(P[0],P[1]),e(P[1],P[2]),e(P[2],P[0])];m=((d[0]>1e-6)&(d[1]>1e-6)&(d[2]>1e-6))|((d[0]<-1e-6)&(d[1]<-1e-6)&(d[2]<-1e-6))
        g[lo[1]:hi[1],lo[0]:hi[0]]+=m
    v=np.zeros(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',v);v=v.reshape(-1,3)
    vi=np.zeros(n*3,np.int32);me.loop_triangles.foreach_get('vertices',vi);W=v[vi.reshape(-1,3)].astype(float)
    wa=np.linalg.norm(np.cross(W[:,1]-W[:,0],W[:,2]-W[:,0]),axis=1)/2;ok=(wa>1e-10)&(abs(a)>1e-12)
    r=np.log2(abs(a[ok])/wa[ok]);r-=np.median(r)
    return dict(neg=int((a<-1e-9).sum()),pos=int((a>1e-9).sum()),zero=int(((abs(a)<=1e-12)&(wa>1e-9)).sum()),min=float(uv.min()),max=float(uv.max()),fill=float((g>0).mean()),overlap=float((g>1).sum()/max(1,(g>0).sum())),area_stretch_p95=float(np.percentile(abs(r),95)) if ok.any() else None)
def join(objs):
    bm=bmesh.new()
    for o in objs:
        t=o.data.copy();t.transform(o.matrix_world)
        if o.matrix_world.determinant()<0:t.flip_normals()
        bm.from_mesh(t)
    return bm
def meas(objs,uv=False,selfx=True):
    r={}
    if not objs:return dict(empty=True)
    # stored corner normals against the face plane
    bad=tot=0
    for o in objs:
        me=o.data;cn=np.zeros(len(me.loops)*3,np.float32);me.corner_normals.foreach_get('vector',cn);cn=cn.reshape(-1,3)
        ls=np.zeros(len(me.polygons),np.int32);me.polygons.foreach_get('loop_total',ls);fn=np.zeros(len(me.polygons)*3,np.float32);me.polygon_normals.foreach_get('vector',fn);fn=np.repeat(fn.reshape(-1,3),ls,0)
        ar=np.zeros(len(me.polygons),np.float32);me.polygons.foreach_get('area',ar);ar=np.repeat(ar,ls)
        d=(cn*fn).sum(1)[ar>1e-9];bad+=int((d<.5).sum());tot+=len(d)
    r['normals_off60']=bad;r['corners']=tot
    if uv:r['uv']=uvstats(objs[0].data)
    bm=join(objs);bb=[v.co for v in bm.verts]
    lo=[min(c[i] for c in bb) for i in range(3)];hi=[max(c[i] for c in bb) for i in range(3)];diag=math.dist(lo,hi)
    r['verts_raw']=len(bm.verts)
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-7*diag);bmesh.ops.triangulate(bm,faces=bm.faces)
    r.update(verts=len(bm.verts),tris=len(bm.faces),nm=sum(len(e.link_faces)>2 for e in bm.edges),open=sum(len(e.link_faces)==1 for e in bm.edges),wind=sum(len(e.link_faces)==2 and not e.is_contiguous for e in bm.edges),
      zero=sum(f.calc_area()<1e-10*diag*diag for f in bm.faces),vol=bm.calc_volume(signed=True),area=sum(f.calc_area() for f in bm.faces),lo=[round(x,5) for x in lo],hi=[round(x,5) for x in hi])
    bm.verts.ensure_lookup_table();bm.faces.ensure_lookup_table();T=BVHTree.FromBMesh(bm)
    if selfx and len(bm.faces)<60000:
        F=[set(v.index for v in f.verts) for f in bm.faces];bm.verts.index_update()
        F=[set(v.index for v in f.verts) for f in bm.faces];x=0
        for i,j in T.overlap(T):
            if i<j and not F[i]&F[j]:
                a,b=bm.faces[i],bm.faces[j]
                # ignore pure touching: need an edge of one passing clearly through the other
                def thru(p,q):
                    n=q.normal;c=q.verts[0].co;d=[(v.co-c).dot(n) for v in p.verts];return min(d)<-1e-5*diag and max(d)>1e-5*diag
                if thru(a,b) and thru(b,a):x+=1
        r['selfx']=x
    pts=[v.co.copy() for v in bm.verts][:40000]+[f.calc_center_median() for f in bm.faces][:40000]
    r['_T']=T;r['_P']=pts;r['diag']=diag;bm.free();return r
def dist(a,b):
    return max(max((a['_T'].find_nearest(p)[3] or 0) for p in b['_P']),max((b['_T'].find_nearest(p)[3] or 0) for p in a['_P']))/a['diag']
def mod(o,t,**k):
    m=o.modifiers.new('m',t)
    for x,y in k.items():setattr(m,x,y)
    bpy.context.view_layer.objects.active=o
    with bpy.context.temp_override(object=o,active_object=o,selected_objects=[o]):bpy.ops.object.modifier_apply(modifier='m')
    return [o]
def ref(rc,inp):
    k,*a=rc.split(':');L={n:imp(p)[0] for n,p in inp.items()};o=L.get('a');P=bpy.ops.mesh
    if k=='prim_cube':P.primitive_cube_add(size=1,scale=(2,3,4));return [bpy.context.object]
    if k=='prim_cyl':P.primitive_cylinder_add(vertices=32,radius=1,depth=2);return [bpy.context.object]
    if k=='prim_cone':P.primitive_cone_add(vertices=32,radius1=1,radius2=.5,depth=2);return [bpy.context.object]
    if k=='prim_uvsphere':P.primitive_uv_sphere_add(segments=32,ring_count=16,radius=1);return [bpy.context.object]
    if k=='prim_ico':P.primitive_ico_sphere_add(subdivisions=4,radius=1);return [bpy.context.object]
    if k=='prim_torus':P.primitive_torus_add(major_segments=48,minor_segments=12,major_radius=1,minor_radius=.25);return [bpy.context.object]
    if k in('ext_top','inset_top'):
        bm=bmesh.new();bm.from_mesh(o.data);f=max(bm.faces,key=lambda f:f.calc_center_median().z)
        if k=='ext_top':
            g=bmesh.ops.extrude_face_region(bm,geom=[f]);bmesh.ops.translate(bm,vec=(0,0,1),verts=[v for v in g['geom'] if isinstance(v,bmesh.types.BMVert)]);bmesh.ops.delete(bm,geom=[f],context='FACES') if f.is_valid else 0
        else:bmesh.ops.inset_individual(bm,faces=[f],thickness=.3,depth=-.5,use_even_offset=True)
        bm.to_mesh(o.data);bm.free();return [o]
    if k=='bevel':return mod(o,'BEVEL',width=float(a[0]),segments=int(a[1]),limit_method='ANGLE',angle_limit=math.radians(30))
    if k=='bool':return mod(o,'BOOLEAN',object=L['b'],operation=a[0],solver='EXACT')
    if k=='subsurf':return mod(o,'SUBSURF',levels=int(a[0]),use_limit_surface=False)
    if k=='remesh':return mod(o,'REMESH',mode='VOXEL',voxel_size=float(a[0]))
    if k=='decimate':return mod(o,'DECIMATE',ratio=float(a[0]))
    if k=='bisect':
        bm=bmesh.new();bm.from_mesh(o.data);n=Vector((1,1,1)).normalized();g=bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=n*.2,plane_no=n,clear_outer=True);bmesh.ops.edgeloop_fill(bm,edges=[e for e in g['geom_cut'] if isinstance(e,bmesh.types.BMEdge)]);bmesh.ops.recalc_face_normals(bm,faces=bm.faces);bm.to_mesh(o.data);bm.free();return [o]
    if k=='smartuv':
        bpy.context.view_layer.objects.active=o;o.select_set(True)
        while o.data.uv_layers:o.data.uv_layers.remove(o.data.uv_layers[0])
        bpy.ops.object.mode_set(mode='EDIT');P.select_all(action='SELECT');bpy.ops.uv.smart_project(angle_limit=math.radians(66),island_margin=.01);bpy.ops.object.mode_set(mode='OBJECT');return [o]
    raise KeyError(k)
R=json.load(open(O+'/results.json'));only=sys.argv[sys.argv.index('--')+2:]
OUT=[];pub=lambda m:{k:v for k,v in m.items() if k[0]!='_'} if m else m
for d in R:
    if only and not any(d['name'].startswith(x) for x in only):continue
    J=dict(name=d['name'],exp=d['vol'])
    s=d['strict'] if d['strict'].get('file') else d.get('loose',{});J['mode']='strict' if d['strict'].get('file') else 'loose' if s.get('file') else 'refused'
    clear();g=ob=rf=None
    try:
        if s.get('file'):
            g=meas(imp(s['file']+'.glb'),bool(d.get('uv')));clear();ob=meas(imp(s['file']+'.obj'),False,False);clear()
        if d['ref'] and all(d['inp'].values()):
            rf=meas(ref(d['ref'],d['inp']),bool(d.get('uv')))
    except Exception as e:J['exc']=repr(e)[:300]
    if g and rf and not g.get('empty') and not rf.get('empty'):J['dist']=dist(g,rf)
    J.update(glb=pub(g),obj=pub(ob),blender=pub(rf),self_vol=s.get('volume'));OUT.append(J)
    f=lambda m:'-' if not m else 'EMPTY' if m.get('empty') else f"t{m['tris']} v{m['vol']:.4f} nm{m['nm']} op{m['open']} w{m['wind']} z{m['zero']} x{m.get('selfx')} n{m['normals_off60']}/{m['corners']}"
    print('J|',J['name'],J['mode'],'exp',d['vol'] and round(d['vol'],4),'|S',f(g),'|O',ob and ob.get('vol') and round(ob['vol'],4),'|B',f(rf),'|d',J.get('dist') and '%.2e'%J['dist'],J.get('exc',''),flush=True)
    if d.get('uv'):print('J|   uv S',g and g.get('uv'),'\nJ|   uv B',rf and rf.get('uv'))
json.dump(OUT,open(O+('/judged_part.json' if only else '/judged.json'),'w'),indent=1)
