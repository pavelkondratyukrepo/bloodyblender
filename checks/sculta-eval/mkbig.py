"""write a closed bumpy torus of about N triangles as binary STL and GLB: python mkbig.py N out_prefix"""
import sys,struct,math,json
import numpy as np
N=int(sys.argv[1]);n=int(math.sqrt(N/4));m=2*n
u=np.arange(m)*2*np.pi/m;v=np.arange(n)*2*np.pi/n;U,V=np.meshgrid(u,v,indexing='ij');r=.3+.02*np.sin(12*U)*np.sin(6*V)
P=np.stack([(1+r*np.cos(V))*np.cos(U),(1+r*np.cos(V))*np.sin(U),r*np.sin(V)],-1).reshape(-1,3).astype('<f4')
i,j=np.meshgrid(np.arange(m),np.arange(n),indexing='ij');a=i*n+j;b=((i+1)%m)*n+j;c=((i+1)%m)*n+(j+1)%n;d=i*n+(j+1)%n
T=np.concatenate([np.stack([a,b,c],-1).reshape(-1,3),np.stack([a,c,d],-1).reshape(-1,3)]).astype('<u4')
print(len(P),len(T))
rec=np.zeros(len(T),dtype=[('n','<f4',3),('v','<f4',(3,3)),('a','<u2')]);rec['v']=P[T]
open(sys.argv[2]+'.stl','wb').write(b'\0'*80+struct.pack('<I',len(T))+rec.tobytes())
G=P[:,[0,2,1]].copy();G[:,2]*=-1;bn=G.tobytes()+T.tobytes()
js=json.dumps({"asset":{"version":"2.0"},"scene":0,"scenes":[{"nodes":[0]}],"nodes":[{"mesh":0,"name":"big"}],"meshes":[{"primitives":[{"attributes":{"POSITION":0},"indices":1}]}],"accessors":[{"bufferView":0,"componentType":5126,"count":len(G),"type":"VEC3","min":G.min(0).tolist(),"max":G.max(0).tolist()},{"bufferView":1,"componentType":5125,"count":int(T.size),"type":"SCALAR"}],"bufferViews":[{"buffer":0,"byteOffset":0,"byteLength":G.nbytes},{"buffer":0,"byteOffset":G.nbytes,"byteLength":T.nbytes}],"buffers":[{"byteLength":len(bn)}]}).encode()
js+=b' '*(-len(js)%4);open(sys.argv[2]+'.glb','wb').write(struct.pack('<4sII',b'glTF',2,28+len(js)+len(bn))+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(bn),b'BIN\0')+bn)
