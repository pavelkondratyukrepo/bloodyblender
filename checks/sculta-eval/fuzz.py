"""Boolean fuzz without an outside judge: checks set identities on volumes.
python fuzz.py SCULTA_MCP SCRIPTS_DIR ROOT SECONDS SEED"""
import sys,random,time,re,json;sys.path.insert(0,sys.argv[2]);from mcpc import Mcp
R=random.Random(int(sys.argv[5]));m=Mcp(sys.argv[1],sys.argv[3])
L='extrude2d([(0,0),(2,0),(2,0.5),(0.5,0.5),(0.5,1.5),(0,1.5)],0,1)'
def prim(snap):
    q=(lambda a,b:round(R.uniform(a,b)*4)/4) if snap else (lambda a,b:round(R.uniform(a,b),4))
    d=lambda:max(.25,q(.3,2.5));at=f'{q(-1,1)},{q(-1,1)},{q(-1,1)}'
    s=R.choice([f'box({d()},{d()},{d()})',f'cyl({d()},{d()},segs={R.choice([6,16,32])})',f'sphere({d()},segs=16,rings=8)',f'cone({d()},{max(.25,q(.2,1))},{d()},segs=16)','torus(1.25,0.5,segs=24,rings=12)',L,f'box({d()},{d()},{d()})'])
    rot=R.choice(['','|rot(0,0,90)','|rot(90,0,0)','|rot(0,0,45)']) if snap else f'|rot({R.uniform(0,360):.3f},{R.uniform(0,360):.3f},{R.uniform(0,360):.3f})'
    return f'{s}{rot}|move({at})'
# a failing assert reports the measured value with 6 decimals
def vol(p):return float(re.search(r'expected ([-\d.e+]+)',m.call('eval',{'code':f'assert volume({p})==-1'})[1])[1])
N=dict(pairs=0,ok=0,refused=0,empty=0,bad=0,approx=0,why={});t0=time.time();ex=[];bad=[]
while time.time()-t0<float(sys.argv[4]):
    snap=R.random()<.6;a,b=prim(snap),prim(snap);N['pairs']+=1;m.call('tx',{'action':'reset'})
    e,x,_=m.call('eval',{'code':f'a={a}\nb={b}'})
    if e:N['input_err']=N.get('input_err',0)+1;ex.append((a,b,'input',x[:200]));continue
    v={}
    for k,o in(('u','a|add(b)'),('i','a|intersect(b)'),('d','a|cut(b)'),('e','b|cut(a)')):
        e,x,_=m.call('eval',{'code':f'{k}={o}'})
        if e:
            if 'empty result' in x:v[k]=0.;N['empty']+=1
            else:
                N['refused']+=1;v[k]=None;w=re.sub(r'[-\d.]+','#',x)[:100];N['why'][w]=N['why'].get(w,0)+1;ex.append((a,b,o,x[:220]))
        else:
            if 'pprox' in x or 'nudg' in x:N['approx']+=1
            v[k]=vol(k)
    v['a']=vol('a');v['b']=vol('b')
    if 'a' not in v or None in v.values():continue
    s=v['a']+v['b'];er=max(abs(v['u']+v['i']-s),abs(v['d']+v['i']-v['a']),abs(v['e']+v['i']-v['b']))/s
    if er>1e-4:N['bad']+=1;bad.append((er,N['pairs']-1,a,b,v))
    else:N['ok']+=1
m.close();print(json.dumps(N,indent=1));bad.sort(key=lambda x:-x[0]);print('BAD',*bad[:6],sep='\n');print('REFUSED',*ex[:8],sep='\n')
