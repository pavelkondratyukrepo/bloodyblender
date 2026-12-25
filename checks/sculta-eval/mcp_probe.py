import sys,json,os,base64,subprocess;sys.path.insert(0,sys.argv[2]);from mcpc import Mcp
W=sys.argv[3];m=Mcp(sys.argv[1],W)
def s(t,a,n=700):
    e,x,im=m.call(t,a);print(f"\n> {t} {json.dumps(a)[:230]}\n[{'ERR' if e else 'ok'} {m.ms:.1f}ms] {x[:n]}"+(f" +{len(im)} image(s) {[len(i['data'])*3//4 for i in im]}B" if im else ''));return im
s('eval',{'code':'units("cm")\nleg=box(5,5,70,at=[(-50,-30,35),(50,-30,35),(-50,30,35),(50,30,35)])\ntop=box(120,80,4)|on(leg)|bevel(top_rim,1,segs=2)|mat("oak",color=(.6,.4,.2))'})
s('inspect',{});s('inspect',{'part':'top'});s('inspect',{'lint':True})
s('tx',{'action':'checkpoint','tag':'t1'})
s('eval',{'code':'top=top|cut(cyl(10,20),at=[(0,0,72)])'})
s('eval',{'code':'x=box(1,1,1)\ntop=top|bevel(all,999,foo=3)'})
s('eval',{'code':'top = topp | cut(cyl(1,1))'})
s('inspect',{})
s('tx',{'action':'undo'});s('tx',{'action':'rollback','tag':'t1'});s('tx',{'action':'rollback','tag':'nope'})
im=s('eval',{'code':'assert size_z(top) == 4\nassert clearance(top,leg) > 1','out':[]})
im=s('export',{'paths':['table.glb','table.png'],'scene':True,'view':'iso','size':512})
s('export',{'path':'../escape.glb','scene':True});s('export',{'path':'C:/Windows/Temp/escape.glb'});s('eval',{'code':'q=load("../in/ico6.obj")'})
s('export',{'path':'table.fbx','scene':True});s('export',{'path':'table.xyz'});s('eval',{'code':5});s('nosuch',{})
s('eval',{'code':'b=box(1,1,1)','scene':'true'})
s('eval',{'code':'y=[1,2,3]\nz=box(y[0],1,1)'});s('eval',{'code':'for i in range(3): box(1,1,1)'});s('eval',{'code':'import bpy'})
s('inspect',{'part':'zzz'});s('eval',{'code':'section(top,72)\nvolume(top)\nfeatures(leg)'},1200)
print('pid',m.p.pid);
if len(sys.argv)>4: print(subprocess.run(['powershell','-NoProfile','-Command',f'(Get-NetTCPConnection -OwningProcess {m.p.pid} -ErrorAction SilentlyContinue|Measure-Object).Count; (Get-NetUDPEndpoint -OwningProcess {m.p.pid} -ErrorAction SilentlyContinue|Measure-Object).Count; (Get-Process -Id {m.p.pid}).Modules.ModuleName -join ","'],capture_output=True,text=True).stdout)
m.close();print(os.listdir(W))
