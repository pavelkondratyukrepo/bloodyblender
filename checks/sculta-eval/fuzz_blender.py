"""The same random pairs as fuzz.py, judged on Blender's own boolean solvers, so the failure rates can be compared.
1) python fuzz_blender.py gen SCULTA_MCP SCRIPTS_DIR ROOT N SEED   (exports N pairs as one OBJ each)
2) blender -b --factory-startup --python fuzz_blender.py -- ROOT N"""
import sys
if sys.argv[1]=='gen':
    sys.path.insert(0,sys.argv[3]);from mcpc import Mcp;import random,re
    src=open(sys.argv[3]+'/fuzz.py').read();ns={'random':random,'R':random.Random(int(sys.argv[6]))};a=src.index("L='extrude2d");b=src.index('# a failing assert');exec(src[a:b],ns)
    m=Mcp(sys.argv[2],sys.argv[4]);k=0
    for i in range(int(sys.argv[5])):
        snap=ns['R'].random()<.6;p,q=ns['prim'](snap),ns['prim'](snap);m.call('tx',{'action':'reset'})
        e,x,_=m.call('eval',{'code':f'a={p}\nb={q}','out':[f'p{i}.obj'],'scene':True});k+=not e
    m.close();print('pairs',k)
else:
    import bpy,bmesh,os,json;R,n=sys.argv[-2:];bad={};tot={}
    def vol(o):
        bm=bmesh.new();bm.from_mesh(o.data);v=bm.calc_volume(signed=True);nm=sum(len(e.link_faces)!=2 for e in bm.edges);bm.free();return v,nm
    for i in range(int(n)):
        f=f'{R}/p{i}.obj'
        if not os.path.exists(f):continue
        for s in('EXACT','MANIFOLD'):
            for o in list(bpy.data.objects):bpy.data.objects.remove(o)
            bpy.ops.wm.obj_import(filepath=f,forward_axis='Y',up_axis='Z');a,b=[bpy.data.objects[x] for x in 'ab'];r={};nm=0
            for k,x,y,op in(('u',a,b,'UNION'),('i',a,b,'INTERSECT'),('d',a,b,'DIFFERENCE'),('e',b,a,'DIFFERENCE')):
                md=x.modifiers.new('m','BOOLEAN');md.object=y;md.operation=op;md.solver=s;dg=bpy.context.evaluated_depsgraph_get();ev=x.evaluated_get(dg)
                class W:data=ev.data
                r[k],c=vol(W);nm+=c;x.modifiers.clear()
            va,vb=vol(a)[0],vol(b)[0];er=max(abs(r['u']+r['i']-va-vb),abs(r['d']+r['i']-va),abs(r['e']+r['i']-vb))/(va+vb);tot[s]=tot.get(s,0)+1
            if er>1e-4:bad.setdefault(s,[]).append((i,round(er,5)))
            if nm:bad.setdefault(s+'_open_or_nonmanifold',[]).append(i)
    print('B|',tot,{k:len(v) for k,v in bad.items()},{k:v[:8] for k,v in bad.items()})
