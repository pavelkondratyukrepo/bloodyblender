"""Shared case list. inputs: name->Sculta code (exported as OBJ for Blender). code: Sculta program, last part is the result.
ref: Blender recipe (see judge.py REF). vol: exact volume where known. IN = folder of files from mkinputs.py."""
from math import pi,sin,cos,radians
def ng(n,r):return n/2*sin(2*pi/n)*r*r   # area of regular n-gon
L='extrude2d([(0,0),(4,0),(4,1),(1,1),(1,3),(0,3)],0,1)'
WEDGE='extrude2d([(0,0),(4,0),(4,1)],0,2)'
STAR='extrude2d([((2 if i%2==0 else 0.8)*cos(i*36*pi/180),(2 if i%2==0 else 0.8)*sin(i*36*pi/180)) for i in range(10)],0,1)'
BR='box(4,2,0.4) | add(box(0.4,2,2),at=[(-1.8,0,1)]) | cut(cyl(0.4,2),at=[(1,0,0)])'
C=[]
def c(name,code,ref=None,inputs=None,vol=None,**k):C.append(dict(name=name,code=code,ref=ref,inputs=inputs or {},vol=vol,**k))
# primitives
c('prim_box','r=box(2,3,4)','prim_cube',vol=24)
c('prim_cyl','r=cyl(1,2,segs=32)','prim_cyl',vol=ng(32,1)*2)
c('prim_cone','r=cone(1,0.5,2,segs=32)','prim_cone',vol=2/3*(ng(32,1)+ng(32,.5)+(ng(32,1)*ng(32,.5))**.5))
c('prim_uvsphere','r=sphere(1,segs=32,rings=16)','prim_uvsphere')
c('prim_icosphere','r=icosphere(1,3)','prim_ico')
c('prim_torus','r=torus(1,0.25,segs=48,rings=12)','prim_torus')
c('prim_text','r=text3d("SCULTA",height=1,depth=0.2)')
c('prim_gear','r=gear(20,module=0.1,h=0.5,bore=0.3)')
c('prim_thread','r=thread(0.8,1,0.25,6)')
# face ops
c('extrude_top','r=box(2,2,2)|extrude(top,1)','ext_top',{'a':'a=box(2,2,2)'},vol=12)
c('extrude_sides','r=box(2,2,2)|extrude(sides,0.5)','',vol=None)
c('inset_top','r=box(2,2,2)|inset(top,0.3,depth=-0.5)','inset_top',{'a':'a=box(2,2,2)'},vol=8-.5/3*(4+1.96+2.8))
# bevels
for s in(1,4):
    c(f'bevel_cube_s{s}',f'r=box(2,2,2)|bevel(all,0.2,segs={s})',f'bevel:0.2:{s}',{'a':'a=box(2,2,2)'})
    c(f'bevel_concave_L_s{s}',f'r={L}|bevel(all,0.15,segs={s})',f'bevel:0.15:{s}',{'a':'a='+L})
c('bevel_wedge14deg',f'r={WEDGE}|bevel(all,0.1)','bevel:0.1:1',{'a':'a='+WEDGE})
c('bevel_star_all',f'r={STAR}|bevel(all,0.08,segs=2)','bevel:0.08:2',{'a':'a='+STAR})
c('bevel_overwide_star',f'r={STAR}|bevel(all,0.6)','bevel:0.6:1',{'a':'a='+STAR})
c('bevel_after_boolean',f'r={BR}|bevel(sharp,0.05,segs=2)','bevel:0.05:2',{'a':'a='+BR})
c('bevel_cyl_rims','r=cyl(1,2)|bevel(top_rim,0.2,segs=3)','')
c('bevel_intersecting_holes','r=box(2,2,2)|cut(cyl(0.5,3))|cut(cyl(0.5,3,axis=x))|bevel(sharp,0.05)','bevel:0.05:1',{'a':'a=box(2,2,2)|cut(cyl(0.5,3))|cut(cyl(0.5,3,axis=x))'})
# booleans
def b(name,a,bb,op,vol=None,at='',**k):
    m={'add':'UNION','cut':'DIFFERENCE','intersect':'INTERSECT'}[op]
    c('bool_'+name,f'_b={bb}\nr={a}|{op}(_b)',f'bool:{m}',{'a':'a='+a,'b':'b='+bb},vol,**k)
B2='box(2,2,2)'
b('union_overlap',B2,'box(2,2,2,at=(1,1,1))','add',15)
b('cut_through',B2,'cyl(0.5,4)','cut',8-ng(32,.5)*2)
b('intersect',B2,'sphere(1.3)','intersect')
b('cut_coplanar_flush',B2,'box(1,1,2,at=(0.5,0.5,0))','cut',6)
b('union_shared_face',B2,'box(2,2,2,at=(2,0,0))','add',16)
b('union_partial_coplanar',B2,'box(2,1,1,at=(2,0,0.5))','add',10)
b('union_identical',B2,B2,'add',8)
b('intersect_identical',B2,B2,'intersect',8)
b('cut_identical',B2,B2,'cut',0,expect='empty')
b('cut_near_coplanar_1e-7',B2,'box(1,1,2.0000001,at=(0,0,0))','cut',6)
b('cut_near_coplanar_1e-5',B2,'box(1,1,1,at=(0,0,0.50001))','cut',7)
b('rot_1e-5deg',B2,'box(2,2,2)|rot(0.00001,0.00001,0)|move(0.5,0,0)','cut')
b('cyl_tangent','cyl(1,2)','cyl(1,2,at=(2,0,0))','add',ng(32,1)*4)
b('cyl_same_axis_coplanar_caps','cyl(1,2)','cyl(0.5,2)','cut',(ng(32,1)-ng(32,.5))*2)
b('sphere_sphere','sphere(1,segs=64,rings=32)','sphere(1,segs=64,rings=32,at=(0.7,0.1,0.2))','cut')
b('torus_torus','torus(1,0.3,segs=64,rings=24)','torus(1,0.3,segs=64,rings=24,at=(1,0,0),rot=(90,0,0))','add')
b('concave_tool',L,STAR,'cut')
b('thread_cut','box(3,3,2)','thread(0.8,1,0.25,10)','cut')
c('bool_24_chain','r=box(6,4,0.5)|cut(cyl(0.2,1),at=[(x-2.5,y-1.5,0) for x in range(6) for y in range(4)])',None,vol=24*.5-24*ng(32,.2)*.5)
c('bool_menger','r=box(3,3,3)'+''.join(f'|cut(box({s},{s},4,at=({x},{y},0)))|cut(box({s},4,{s},at=({x},0,{y})))|cut(box(4,{s},{s},at=(0,{x},{y})))' for s,x,y in [(1,0,0)]+[(1/3,x,y) for x in(-1,0,1) for y in(-1,0,1) if (x,y)!=(0,0)]),None,vol=27*(20/27)**2)
# modifiers
c('array','r=box(1,1,1)|array(5,(1.5,0,0))',None,vol=5)
c('array_touching','r=box(1,1,1)|array(5,(1,0,0))',None,vol=5)
c('radial','r=box(1,0.2,1)|radial(8,r=2)',None,vol=1.6)
c('mirror_offset',f'r={L}|move(0.5,0,0)|mirror(x)',None,vol=12)
c('neg_scale',f'r={L}|scale(-1,1,1)',None,vol=6)
c('subsurf_cube2','r=box(2,2,2)|subsurf(2)','subsurf:2',{'a':'a=box(2,2,2)'})
c('subsurf_L3',f'r={L}|subsurf(3)','subsurf:3',{'a':'a='+L})
c('subsurf_crease','r=box(2,2,2)|subsurf(2,crease=true)',None)
c('shell_open','r=box(2,2,2)|shell(0.1)',None,vol=8-1.8*1.8*1.9)
c('solidify_L',f'r={L}|solidify(0.1)',None)
c('twist','r=box(1,1,4)|deform("twist",axis=z,angle=180,subdivs=4)',None)
c('bisect','r=sphere(1)|bisect(normal=(1,1,1),offset=0.2)','bisect',{'a':'a=sphere(1)'})
c('remesh',f'r={BR}|remesh(0.05)','remesh:0.05',{'a':'a='+BR})
c('sweep_bend','r=sweep([(-0.1,-0.1),(0.1,-0.1),(0.1,0.1),(-0.1,0.1)],[(0,0,0),(1,0,0),(1,1,0),(1,1,1)])',None)
c('sweep_selfcross','r=tube([(0,0,0),(2,0,0),(2,2,0),(1,2,0),(1,-1,0)],r=0.2)',None)
c('extrude2d_selfcross','r=extrude2d([(0,0),(2,2),(2,0),(0,2)],0,1)',None,expect='error')
c('extrude2d_cw','r=extrude2d([(0,0),(0,2),(2,2),(2,0)],0,1)',None,vol=4)
c('extrude2d_hole','r=extrude2d([(0,0),(4,0),(4,4),(0,4)],0,1,holes=[[(1,1),(1,2),(2,2),(2,1)]])',None,vol=15)
c('loft_mismatch','r=loft([(0,[(1,0),(0,1),(-1,0),(0,-1)]),(2,[(1,1),(-1,1),(-1,-1),(1,-1),(1.2,0)])])',None)
# decimate / LOD
c('decimate_ico_50','r=load("IN/ico6.obj",yup=false)|decimate(ratio=0.5)','decimate:0.5',{'a':'a=load("IN/ico6.obj",yup=false)'})
c('decimate_ico_05','r=load("IN/ico6.obj",yup=false)|decimate(ratio=0.05)','decimate:0.05',{'a':'a=load("IN/ico6.obj",yup=false)'})
c('decimate_bracket',f'r={BR}|bevel(sharp,0.05,segs=4)|decimate(ratio=0.2)','decimate:0.2',{'a':f'a={BR}|bevel(sharp,0.05,segs=4)'})
c('decimate_uv','r=icosphere(1,4)|unwrap()|decimate(ratio=0.3)',None,uv=1)
# UV
c('uv_cube','r=box(2,2,2)|unwrap()','smartuv',{'a':'a=box(2,2,2)'},uv=1)
c('uv_cyl','r=cyl(1,2)|unwrap()','smartuv',{'a':'a=cyl(1,2)'},uv=1)
c('uv_torus','r=torus(1,0.3)|unwrap()','smartuv',{'a':'a=torus(1,0.3)'},uv=1)
c('uv_bracket',f'r={BR}|bevel(sharp,0.05,segs=2)|unwrap()','smartuv',{'a':f'a={BR}|bevel(sharp,0.05,segs=2)'},uv=1)
c('uv_organic','r=load("IN/ico6.obj",yup=false)|deform("noise",amount=0.3,scale=1.5)|unwrap()','smartuv',{'a':'a=load("IN/ico6.obj",yup=false)|deform("noise",amount=0.3,scale=1.5)'},uv=1)
c('uv_after_boolean','r=box(2,2,2)|unwrap()|cut(cyl(0.5,3))',None,uv=1)
# bad input
for n in('open_box','flipped','one_flipped','edge_touch','fin','overlap_shells','dups'):
    c('bad_load_'+n,f'r=load("IN/{n}.obj",yup=false)',None,bad=1)
    c('bad_cut_'+n,f'r=load("IN/{n}.obj",yup=false)|cut(cyl(0.3,8))','bool:DIFFERENCE',{'b':'b=cyl(0.3,8)','a':f'!IN/{n}.obj'},bad=1)
    c('bad_repair_'+n,f'r=load("IN/{n}.obj",yup=false)|repair()',None,bad=1)
# found by fuzz.py (seed 1): strict mode reports success, volume is wrong
b('fuzz1_cut_cone','cone(1.0,1.0,2.0,segs=16)|rot(0,0,45)|move(-0.75,-0.25,-0.25)','box(1.25,0.5,0.5)|rot(0,0,45)|move(0.5,-0.75,-0.25)','cut')
b('fuzz1_cut_cyl','cyl(1.0,1.25,segs=16)|rot(0,0,45)|move(-0.25,0.0,-0.25)','box(1.75,0.5,1.0)|rot(0,0,45)|move(1.0,-0.5,-0.75)','cut')
b('fuzz1_add_cyl','cyl(1.0,1.25,segs=16)|rot(0,0,45)|move(-0.25,0.0,-0.25)','box(1.75,0.5,1.0)|rot(0,0,45)|move(1.0,-0.5,-0.75)','add')
b('fuzz1_cut_torus','cyl(0.5,2.25,segs=16)|rot(0,0,90)|move(0.5,-0.25,0.25)','torus(1.25,0.5,segs=24,rings=12)|rot(0,0,90)|move(0.5,-0.5,0.75)','cut')
b('fuzz1_refused_intersect','box(1.75,1.0,2.5)|rot(0,0,90)|move(0.5,-1.0,0.75)','extrude2d([(0,0),(2,0),(2,0.5),(0.5,0.5),(0.5,1.5),(0,1.5)],0,1)|rot(90,0,0)|move(-0.75,0.0,-1.0)','intersect')
