import json
R=json.load(open('lpb.json')); t=json.load(open('tree522.json',encoding='utf-8'))
CODE={'c','cc','cpp','cxx','h','hh','hpp','inl','py','glsl','msl','metal','mm','m','cl','cu','osl','bsl','cmake','sh'}
TAB={'source/blender/draw/engines/eevee/eevee_lut.cc','source/blender/blenlib/intern/smaa_textures.cc','extern/audaspace/src/respec/JOSResampleReaderCoeffHigh.cpp','extern/audaspace/src/respec/JOSResampleReaderCoeffMedium.cpp'}
code=[(e['path'],e['size']) for e in t['tree'] if e['type']=='blob' and e['path'].rsplit('.',1)[-1] in CODE and e['path'] not in TAB]
def r(p):
    if p.startswith('intern/cycles'): return R['intern/cycles']
    if p.startswith('intern'): return R['intern other']
    if p.startswith('extern'): return R['extern']
    if p.startswith('scripts'): return 1/39.55
    return R['source/blender (all)']
L=lambda *q:sum(s*r(p) for p,s in code if any(p.startswith(x) for x in q))/1000
P=lambda n,*q:(print(f'{n:52} {L(*q):7.0f}k'),L(*q))[1]
sb=P('source/blender','source/blender/');cy=P('cycles','intern/cycles/');it=P('intern all','intern/');ex=P('extern','extern/');sc=P('scripts','scripts/')
print('TOTAL shipped',sb+it+ex+sc,' own (no extern)',sb+it+sc)
e='source/blender/editors/'
print('-- human-hands')
h=0
for n,q in {'editors/space_* (editor windows)':[e+'space_'],'editors/interface+screen+gizmo_library':[e+'interface/',e+'screen/',e+'gizmo_library/'],'editors/transform':[e+'transform/'],'editors/sculpt_paint':[e+'sculpt_paint/'],'windowmanager':['source/blender/windowmanager/'],'blenfont':['source/blender/blenfont/'],'intern/ghost+wayland':['intern/ghost/','intern/wayland_dynload/'],'draw overlay engine':['source/blender/draw/engines/overlay/'],'bl_ui panels/menus (py)':['scripts/startup/bl_ui/','scripts/startup/bl_app_templates_system/'],'keymaps/presets/themes (py)':['scripts/presets/','scripts/modules/bl_keymap_utils/'],'UI addons':['scripts/addons_core/node_wrangler/','scripts/addons_core/viewport_vr_preview/','scripts/addons_core/ui_translate/','scripts/addons_core/pose_library/','scripts/addons_core/bl_pkg/']}.items(): h+=P(n,*q)
print('HANDS sum',h,'share of own',h/(sb+it+sc))
print('-- could be dropped')
d=0
for n,q in {'freestyle':['source/blender/freestyle/','scripts/freestyle/','source/blender/bindings'],'video sequencer':['source/blender/sequencer/'],'grease pencil editors':[e+'grease_pencil/',e+'gpencil_legacy/','source/blender/draw/engines/gpencil/','source/blender/io/grease_pencil/'],'motion tracking libmv+mask':['intern/libmv/',e+'mask/'],'mantaflow+old physics ed':['intern/mantaflow/',e+'physics/'],'compositor':['source/blender/compositor/','source/blender/nodes/composite/'],'texture nodes':['source/blender/nodes/texture/']}.items(): d+=P(n,*q)
print('DROP sum',d,'share',d/(sb+it+sc))
print('-- subs')
for n,q in {'mesh editing':['source/blender/bmesh/',e+'mesh/','source/blender/geometry/'],'object ops':[e+'object/'],'modifiers':['source/blender/modifiers/'],'geo nodes+functions+fn nodes':['source/blender/nodes/geometry/','source/blender/nodes/function/','source/blender/functions/'],'nodes/intern':['source/blender/nodes/intern/'],'sculpt_paint':[e+'sculpt_paint/'],'anim/rig':['source/blender/animrig/',e+'animation/',e+'armature/','source/blender/depsgraph/','source/blender/ikplugin/','intern/itasc/','intern/iksolver/'],'rigify':['scripts/addons_core/rigify/'],'cycles':['intern/cycles/'],'eevee+shader nodes':['source/blender/draw/engines/eevee/','source/blender/nodes/shader/'],'gpu':['source/blender/gpu/'],'draw all':['source/blender/draw/'],'compositor':['source/blender/compositor/','source/blender/nodes/composite/'],'simulation':['source/blender/simulation/','intern/mantaflow/','intern/rigidbody/'],'uv':[e+'uvedit/','intern/slim/'],'io C++':['source/blender/io/'],'io py gltf+fbx+bvh':['scripts/addons_core/io_'],'blend':['source/blender/blenloader','source/blender/makesdna/'],'pyapi':['source/blender/python/','source/blender/makesrna/'],'blenkernel':['source/blender/blenkernel/'],'blenlib':['source/blender/blenlib/'],'imbuf':['source/blender/imbuf/']}.items(): P(n,*q)
