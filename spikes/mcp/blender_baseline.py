"""Times the installed Blender MCP server with the same stdio method as client.py. Scratch scene only."""
import base64, json, os, statistics as st, struct, subprocess, sys, time
EXE = os.path.expandvars(r"%APPDATA%\Claude\Claude Extensions\ant.dir.gh.blender.blender-mcp\.venv\Scripts\blender-mcp.exe")
OUT = os.path.abspath("out-blender").replace("\\", "/"); os.makedirs(OUT, exist_ok=True)

class Srv:
    def __init__(s):
        s.t0 = time.perf_counter(); s.n = 0; s.last = b""
        s.p = subprocess.Popen([EXE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    def req(s, m, params=None):
        s.n += 1; d = {"jsonrpc": "2.0", "id": s.n, "method": m}
        if params is not None: d["params"] = params
        s.p.stdin.write(json.dumps(d).encode() + b"\n"); s.p.stdin.flush()
        while True:
            s.last = s.p.stdout.readline(); r = json.loads(s.last)
            if r.get("id") == s.n: return r
    def init(s):
        s.req("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
        c = (time.perf_counter() - s.t0) * 1000
        s.p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); s.p.stdin.flush(); return c
    def tool(s, tool_, /, **a): return s.req("tools/call", {"name": tool_, "arguments": a})
    def code(s, c): return s.tool("execute_blender_code", code=c)
    def close(s): s.p.stdin.close(); return s.p.wait(20)

def text(r): return r["result"]["content"][0].get("text", "") if "result" in r else json.dumps(r["error"])
def bench(label, n, f):
    ts = []
    for _ in range(n):
        t = time.perf_counter(); f(); ts.append((time.perf_counter() - t) * 1000)
    ts.sort(); print(f"{label}, {n} calls: median {st.median(ts):.2f} ms, p95 {ts[int(n * .95)]:.2f}, max {ts[-1]:.2f}; reply {len(s.last)} bytes", flush=True)

SNAP = "import bpy\nS={k:sorted(x.name for x in getattr(bpy.data,k)) for k in dir(bpy.data) if isinstance(getattr(bpy.data,k),bpy.types.bpy_prop_collection)}\nw=bpy.data.window_managers[0].windows[0]\nresult={'data':S,'scene':w.scene.name,'ws':w.workspace.name,'dirty':bpy.data.is_dirty,'engine':bpy.data.scenes['Scene'].render.engine,'res':[bpy.data.scenes['Scene'].render.resolution_x,bpy.data.scenes['Scene'].render.resolution_y,bpy.data.scenes['Scene'].render.resolution_percentage],'out':bpy.data.scenes['Scene'].render.filepath,'sel':[o.name for o in bpy.data.scenes['Scene'].view_layers[0].objects if o.select_get(view_layer=bpy.data.scenes['Scene'].view_layers[0])],'cube':list(bpy.data.objects['Cube'].location)}"
def snap(): return json.loads(text(s.code(SNAP)))["result"]
SETUP = """import bpy, math
sc=bpy.data.scenes.new('bbx_scene'); bpy.data.window_managers[0].windows[0].scene=sc
def ob(n,d,loc,rot=(0,0,0)):
    o=bpy.data.objects.new(n,d); o.location=loc; o.rotation_euler=rot; sc.collection.objects.link(o); return o
m=bpy.data.meshes.new('bbx_cube'); m.from_pydata([(x,y,z) for x in(-1,1) for y in(-1,1) for z in(-1,1)],[],[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]); ob('bbx_Cube',m,(0,0,0))
l=bpy.data.lights.new('bbx_light','SUN'); l.energy=3; ob('bbx_Light',l,(4,1,6),(0.6,0.2,0))
sc.camera=ob('bbx_Camera',bpy.data.cameras.new('bbx_cam'),(7.36,-6.93,4.96),(1.109,0,0.815))
sc.render.resolution_x=512; sc.render.resolution_y=384
result={'n':len(sc.objects)}"""
ADD = """import bpy, bmesh
sc=bpy.data.scenes['bbx_scene']; bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1.0)
m=bpy.data.meshes.new('bbx_b%d'); bm.to_mesh(m); nm=sum(not e.is_manifold for e in bm.edges); bm.free()
o=bpy.data.objects.new('bbx_b%d',m); o.location=(%d,0,0); sc.collection.objects.link(o)
result={'name':o.name,'faces':len(m.polygons),'non_manifold_edges':nm}"""
CLEAN = """import bpy
B=%r
bpy.data.window_managers[0].windows[0].scene=bpy.data.scenes['Scene']
for k in ('scenes','objects','meshes','lights','cameras','materials','images','worlds','collections','actions'):
    c=getattr(bpy.data,k)
    for x in [x for x in c if x.name not in B[k]]: c.remove(x)
result={}"""

DEADLINE = time.time() + 85   # leave time for cleanup: an earlier run was killed before it
def go(f, *a):
    if time.time() > DEADLINE: print("SKIPPED, out of time:", a[:1]); return
    f(*a)
part = sys.argv[1]
s = Srv(); s.init(); before = snap()
try:
    s.code(SETUP)
    batch = "import bpy, bmesh\nsc=bpy.data.scenes['bbx_scene']\nfor i in range(20,200):\n    bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1.0); m=bpy.data.meshes.new('bbx_b%d'%i); bm.to_mesh(m); bm.free()\n    o=bpy.data.objects.new('bbx_b%d'%i,m); o.location=(i%9,0,0); sc.collection.objects.link(o)\nresult={'n':len(sc.objects)}"
    if part == "query":
        i = iter(range(20)); go(bench, "add cube through Python", 20, lambda: (lambda k: s.code(ADD % (k, k, k % 9)))(next(i)))
        go(bench, "add 180 cubes in one Python call", 1, lambda: s.code(batch)); print("  ", " ".join(text(json.loads(s.last)).split()))
        go(bench, "get_objects_summary (203 objects)", 20, lambda: s.tool("get_objects_summary"))
        go(bench, "export glb through Python (201 meshes)", 5, lambda: s.code(f"import bpy\nresult={{'r':list(bpy.ops.export_scene.gltf(filepath='{OUT}/b.glb',use_active_scene=True))}}")); print("  ", " ".join(s.last.decode()[:300].split()), os.path.getsize(f"{OUT}/b.glb") if os.path.exists(f"{OUT}/b.glb") else "no file")
    if part == "image":
        for eng in ("BLENDER_WORKBENCH", "BLENDER_EEVEE"):
            s.code(f"import bpy\nbpy.data.scenes['bbx_scene'].render.engine='{eng}'\nresult={{}}")
            go(bench, f"render_viewport_to_path 512x384 {eng}", 5, lambda: s.tool("render_viewport_to_path", output_path=f"{OUT}/{eng}.png")); print("  ", " ".join(text(json.loads(s.last)).split())[:260])
        go(bench, "render_thumbnail_to_path EEVEE", 5, lambda: s.tool("render_thumbnail_to_path", output_path=f"{OUT}/thumb.png")); print("  ", " ".join(text(json.loads(s.last)).split())[:260])
        for nm, a in (("get_screenshot_of_window_as_image", {}), ("get_screenshot_of_area_as_image", {"area_ui_type": "VIEW_3D"})):
            go(bench, nm, 4, lambda: s.tool(nm, **a)); c = json.loads(s.last)["result"]["content"]
            print("   content", [(x["type"], struct.unpack(">II", base64.b64decode(x["data"])[16:24]) if x["type"] == "image" else x["text"][:200]) for x in c])
    if part == "errors":
        O = "import bpy\n"
        for label, f in [("python syntax", lambda: s.code("x = (")), ("typo in attribute", lambda: s.code(O + "bpy.data.objects['bbx_Cube'].locaton = (1,2,3)")),
            ("missing object in code", lambda: s.code(O + "bpy.data.objects['nope'].location")), ("missing object, typed tool", lambda: s.tool("get_object_detail_summary", name="nope")),
            ("operator context", lambda: s.code(O + "bpy.ops.mesh.extrude_region_move()")), ("bad enum", lambda: s.code(O + "bpy.data.objects['bbx_Cube'].modifiers.new('a','NOPE')")),
            ("size 0 cube", lambda: s.code("import bmesh\nbm=bmesh.new(); bmesh.ops.create_cube(bm,size=0.0); result={'verts':len(bm.verts),'area':sum(f.calc_area() for f in bm.faces)}; bm.free()")),
            ("failure half way", lambda: s.code(O + "bpy.data.objects['bbx_Cube'].location.x=5\nraise ValueError('late')")),
            ("  state after it", lambda: s.code(O + "result={'x':bpy.data.objects['bbx_Cube'].location.x}")),
            ("wrong argument type", lambda: s.tool("get_object_detail_summary", name=5)), ("missing argument", lambda: s.tool("get_object_detail_summary")),
            ("unknown argument", lambda: s.tool("get_object_detail_summary", name="bbx_Cube", nmae="x")), ("unknown tool", lambda: s.tool("nope_tool")), ("unknown method", lambda: s.req("nope/method"))]:
            r = f(); print(f"{label}: isError={r.get('result', {}).get('isError')} | {' '.join(text(r).split())[:430]}", flush=True)
finally:
    print("cleanup:", " ".join(text(s.code(CLEAN % (before["data"],))).split())[:300]); after = snap()
    print("state identical to before:", after == before, {k: (before[k], after[k]) for k in before if before[k] != after[k]} or ""); s.close()
if part != "errors": sys.exit()
cold = []
for _ in range(8):
    x = Srv(); cold.append(x.init()); x.close()
print(f"cold start to initialize reply, 8 runs, Blender already open: median {st.median(cold):.0f} ms, min {min(cold):.0f}, max {max(cold):.0f}")
