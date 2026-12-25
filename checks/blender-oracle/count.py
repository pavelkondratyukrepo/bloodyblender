import bpy, collections, json, sys
out={}
out['version']=bpy.app.version_string; out['hash']=bpy.app.build_hash.decode()
ops={m:len(dir(getattr(bpy.ops,m))) for m in dir(bpy.ops)}
out['ops_total']=sum(ops.values()); out['op_modules']=len(ops)
out['ops']=dict(sorted(ops.items(),key=lambda x:-x[1]))
params=0; py=0
for m in dir(bpy.ops):
    for o in dir(getattr(bpy.ops,m)):
        try: params+=len(getattr(getattr(bpy.ops,m),o).get_rna_type().properties)-1
        except Exception: pass
        if hasattr(bpy.types,m.upper()+'_OT_'+o): py+=1
out['op_params']=params; out['ops_also_in_bpy_types']=py
names=dir(bpy.types)
out['bpy_types_dir']=len(names)
allt=[getattr(bpy.types,n,None) for n in names]
rn=[t for t in allt if isinstance(t,type) and hasattr(t,'bl_rna')]
ui=(bpy.types.Panel,bpy.types.Menu,bpy.types.Header,bpy.types.UIList,bpy.types.Operator)
uis=[t for t in rn if issubclass(t,ui)]
data=[t for t in rn if not issubclass(t,ui)]
out['rna_types']=len(rn); out['ui_classes']=len(uis); out['rna_non_ui']=len(data)
own=fn=0
for t in data:
    b=t.bl_rna.base
    bp=set(b.properties.keys()) if b else set(); bf=set(b.functions.keys()) if b else set()
    own+=len(set(t.bl_rna.properties.keys())-bp); fn+=len(set(t.bl_rna.functions.keys())-bf)
out['rna_props_own']=own; out['rna_funcs_own']=fn
for k in ('Panel','Menu','Header'): out[k]=sum(issubclass(t,getattr(bpy.types,k)) for t in uis)
def leaf(base): return [t for t in rn if issubclass(t,base) and not any(u is not t and issubclass(u,t) for u in rn)]
nodes=leaf(bpy.types.Node)
out['node_classes_leaf']=len(nodes)
c=collections.Counter(t.__name__.split('Node')[0]+'Node' for t in nodes); out['node_by_prefix']=c.most_common()
inst={}; union=set()
for tt in ('ShaderNodeTree','GeometryNodeTree','CompositorNodeTree','TextureNodeTree'):
    try: ng=bpy.data.node_groups.new('t',tt)
    except Exception as e: inst[tt]=str(e); continue
    ok=0
    for t in nodes:
        try: ng.nodes.new(t.__name__); ok+=1; union.add(t.__name__)
        except Exception: pass
    inst[tt]=ok
out['instantiable_nodes']=inst; out['instantiable_union']=len(union)
en=lambda T,p:[i.identifier for i in T.bl_rna.properties[p].enum_items]
out['modifiers']=len(en(bpy.types.Modifier,'type')); out['modifier_names']=en(bpy.types.Modifier,'type')
for T,p in (('Constraint','type'),('Strip','type'),('ID','id_type'),('Space','type')):
    try: out['enum_'+T]=len(en(getattr(bpy.types,T),p))
    except Exception as e: out['enum_'+T]=repr(e)
out['id_classes']=len(leaf(bpy.types.ID))
out['io_ops']=sorted(m+'.'+o for m in dir(bpy.ops) for o in dir(getattr(bpy.ops,m)) if 'import' in o or 'export' in o)
for a in ('alembic','ffmpeg','ocio','oiio','opensubdiv','openvdb','sdl','usd'):
    x=getattr(bpy.app,a,None); out['lib_'+a]=getattr(x,'version_string',None) or str(getattr(x,'version',None))
json.dump(out,open(sys.argv[-1],'w'),indent=1)
