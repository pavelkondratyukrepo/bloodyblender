import numpy as np, time, sys
def say(n,t): print(n, int((time.perf_counter()-t)*1e6), 0, 0, file=sys.stderr)
n=5_000_000; i=np.arange(n)
src=np.stack([(i%1000)*.01,(i%777)*.02,(i%333)*.03],1).astype(np.float32)
R=np.array([[.8,-.6,0],[.6,.8,0],[0,0,1.1]],np.float32); T=np.array([1.5,-2.5,.25],np.float32)
w,h=1000,500; rng=np.random.default_rng(1); nv=(w+1)*(h+1); perm=rng.permutation(nv).astype(np.uint32)
o=rng.permutation(w*h*2); q=o//2; a=(q//w)*(w+1)+q%w; c=a+w+1; odd=o%2==1
tris=np.stack([perm[np.where(odd,a+1,a)],perm[np.where(odd,c+1,a+1)],perm[c]],1)
def adj(t):
    f=t.ravel().astype(np.uint64); g=np.roll(t,-1,1).ravel().astype(np.uint64)
    k=(np.minimum(f,g)<<np.uint64(32))|np.maximum(f,g)
    s=np.argsort(k,kind='stable'); ks=k[s]; m=np.flatnonzero(ks[1:]==ks[:-1])
    tw=np.full(k.size,0xffffffff,np.uint32); tw[s[m]]=s[m+1]; tw[s[m+1]]=s[m]; return tw
for r in range(4):
    t=time.perf_counter(); d=src@R.T; d+=T; say('transform',t)
    t=time.perf_counter(); tw=adj(tris); say('adjacency',t); assert (tw==0xffffffff).sum()==3000  # grid boundary
