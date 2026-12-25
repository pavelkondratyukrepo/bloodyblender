import json,struct,sys
for f in sys.argv[1:]:
    b=open(f,'rb').read();n=struct.unpack('<I',b[12:16])[0];j=json.loads(b[20:20+n])
    print(f.split('/')[-1],len(b));print('  nodes',[(x.get('name'),'mesh' in x,{k:[round(q,3) for q in x[k]] for k in('translation','rotation','scale','matrix') if k in x},x.get('children')) for x in j.get('nodes',[])][:8])
    for m in j.get('meshes',[])[:6]:print('  mesh',m.get('name'),[(sorted(p['attributes']),j['accessors'][p['indices']]['count']//3 if 'indices' in p else None,p.get('material'),len(p.get('targets',[]))) for p in m['primitives']])
    print('  mats',json.dumps(j.get('materials'))[:900]);print('  images',len(j.get('images',[])),'skins',len(j.get('skins',[])),'anims',len(j.get('animations',[])),'ext',j.get('extensionsUsed'))
