"""python run_cases.py SCULTA_EXE IN_DIR OUT_DIR -> OUT_DIR/results.json (runs every case in cases.py once through the CLI)"""
import sys,os,json,subprocess,time;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from cases import C
X,IN,O=sys.argv[1:4]
def ev(code,outs,strict=True):
    t=time.perf_counter()
    p=subprocess.run([X,'eval','--json','--critique',*([] if strict else ['--no-strict']),*sum((['--out',o] for o in outs),[]),'-'],input=code.replace('IN/',IN+'/').encode(),capture_output=True,timeout=100,cwd=O)
    return p.returncode,p.stdout.decode(errors='replace'),p.stderr.decode(errors='replace'),(time.perf_counter()-t)*1000
R=[]
for c in C:
    d=dict(c);inp={}
    for k,code in c['inputs'].items():
        if code[0]=='!': inp[k]=code[1:].replace('IN/',IN+'/');continue
        f=f"{O}/{c['name']}.{k}.obj";rc,*e=ev(code,[f],False);inp[k]=f if rc==0 else None
        if rc: print('INPUT FAIL',c['name'],e)
    d['inp']=inp
    for mode in('strict','loose'):
        f=f"{O}/{c['name']}{'' if mode=='strict' else '.loose'}"
        for x in('.glb','.obj'):
            if os.path.exists(f+x):os.remove(f+x)
        rc,so,se,ms=ev(c['code'],[f+'.glb',f+'.obj'],mode=='strict')
        r=dict(rc=rc,ms=ms,err=se.strip()[-600:])
        try:
            j=json.loads(so);p=j['parts'].get('r',{});r.update({k:p.get(k) for k in('verts','faces','tris','watertight','non_manifold_edges','boundary_edges','components','volume','consistent_winding')});r['warn']=j['warnings'];r['approx']=j['boolean_approximate'];r['ok']=j['ok'];r['lint']=j.get('lint') or [l for l in j['text'].splitlines() if 'lint' in l]
        except Exception as e: r['raw']=so[-600:]
        d[mode]=r
        if rc==0: d[mode]['file']=f
        if mode=='strict' and rc==0: break
    R.append(d);s=d['strict'];print(c['name'],s['rc'],s.get('volume'),(s.get('warn') or s['err'] or s.get('raw','') or '')if s['rc'] or s.get('warn') else '',[l[:110] for l in s.get('lint') or []] if s['rc']==0 else 'loose rc=%s %s'%(d['loose']['rc'],d['loose'].get('volume')),flush=True)
json.dump(R,open(O+'/results.json','w'),indent=1)
