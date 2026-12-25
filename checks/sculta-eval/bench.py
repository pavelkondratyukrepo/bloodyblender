"""python bench.py SCULTA SCULTA_MCP BLENDER IN_1M.glb SCRIPTS_DIR ROOT : wall times, median (min-max)"""
import sys,subprocess,time,os,statistics as st,re,collections
X,XM,B,G,D,W=sys.argv[1:7];sys.path.insert(0,D);from mcpc import Mcp
env=dict(os.environ,SCULTA_MAX_FACES='5000000',SCULTA_MAX_IMPORT_BYTES='500000000');T=time.perf_counter
def show(n,v):print(f'{n:44s} {st.median(v):9.0f} ms  ({min(v):.0f}-{max(v):.0f}, n={len(v)})',flush=True)
def cli(n,code,k,out=None):
    v=[]
    for _ in range(k):
        t=T();p=subprocess.run([X,'eval',*(['--out',out] if out else []),'-'],input=code.encode(),capture_output=True,env=env,cwd=W);v.append((T()-t)*1000)
        if p.returncode:print(n,'FAILED',(p.stdout+p.stderr)[:300]);return
    show('sculta '+n,v)
part='r=box(4,2,0.4)|add(box(0.4,2,2),at=[(-1.8,0,1)])|cut(cyl(0.4,2),at=[(1,0,0)])|bevel(sharp,0.05,segs=2)'
which=sys.argv[7:]
if 'small' in which:
    v=[]
    for _ in range(9):t=T();subprocess.run([X,'version'],capture_output=True);v.append((T()-t)*1000)
    show('sculta process start (version)',v);cli('cold: bracket + GLB',part,9,W+'/b.glb')
    v=[]
    for _ in range(9):t=T();m=Mcp(XM,W);v.append((T()-t)*1000);m.call('eval',{'code':part});m.close()
    show('sculta-mcp start to ready',v);m=Mcp(XM,W);v=[]
    for i in range(30):m.call('tx',{'action':'reset'});m.call('eval',{'code':part.replace('0.05',f'0.05{i:02d}')});v.append(m.ms)
    show('sculta-mcp warm: bracket',v);m.close()
    c="import bpy;bpy.ops.mesh.primitive_cube_add();bpy.ops.export_scene.gltf(filepath=r'%s/bc.glb')"%W
    for n,a in(('blender start and quit',['--python-expr','pass']),('blender cold: cube + GLB',['--python-expr',c])):
        v=[]
        for _ in range(5):t=T();subprocess.run([B,'-b','--factory-startup',*a],capture_output=True);v.append((T()-t)*1000)
        show(n,v)
if 'big' in which:
    L=f'a=load("{G}")';cli('1M load',L,3);cli('1M load + export GLB',L,3,W+'/x.glb');cli('1M load + cut box',L+'\nr=a|cut(box(1,1,1,at=(1,0,0)))',2)
if 'dec' in which:cli('1M load + decimate 0.1',f'a=load("{G}")|decimate(ratio=0.1)',2)
if 'bl' in which:
    r=collections.defaultdict(list)
    for _ in range(3):
        for n,q in re.findall(r'T\| (.+) (\d+)',subprocess.run([B,'-b','--factory-startup','--python',D+'/bench_blender.py','--',G,W],capture_output=True,text=True).stdout):r[n].append(int(q))
    for n,q in r.items():show('blender 1M '+n,q)
