"""Minimal stdio MCP client (stdlib). Library: Mcp(exe, root); .call(tool, args) -> (is_error, text, images)"""
import json,subprocess,sys,time
class Mcp:
    def __init__(s,exe,root,env=None):
        s.p=subprocess.Popen([exe,'--root',root],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root,env=env)
        s.i=0
        s.init=s.req('initialize',{'protocolVersion':'2024-11-05','capabilities':{},'clientInfo':{'name':'test-client','version':'0'}})
        s.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n');s.p.stdin.flush()
    def req(s,m,p):
        s.i+=1
        s.p.stdin.write((json.dumps({'jsonrpc':'2.0','id':s.i,'method':m,'params':p})+'\n').encode());s.p.stdin.flush()
        while True:
            l=s.p.stdout.readline()
            if not l: raise EOFError(s.p.stderr.read().decode())
            d=json.loads(l)
            if d.get('id')==s.i: return d
    def call(s,t,a):
        t0=time.perf_counter();d=s.req('tools/call',{'name':t,'arguments':a});s.ms=(time.perf_counter()-t0)*1000
        if 'error' in d: return True,'RPC '+json.dumps(d['error']),[]
        r=d['result'];return r.get('isError',False),'\n'.join(c.get('text','') for c in r['content'] if c['type']=='text'),[c for c in r['content'] if c['type']=='image']
    def close(s):
        s.p.stdin.close();s.p.wait(10)
