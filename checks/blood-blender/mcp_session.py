"""Use blood-blender's MCP server as an agent would: start time, tool list, a small textured scene, undo, bad input.

python mcp_session.py blood-blender.exe OUT_FOLDER

Our own code for testing lassejlv/blood-blender (commit 536c3f4, GPL-3.0). GPL-3.0-or-later.
"""
import json, os, struct, subprocess, sys, time, zlib

exe, out = sys.argv[1], os.path.abspath(sys.argv[2]).replace("\\", "/")
os.makedirs(out, exist_ok=True)


def checker(path, n=64):
    rows = b"".join(b"\0" + b"".join(bytes((230, 60, 40) if (x // 8 + y // 8) % 2 else (240, 240, 220)) for x in range(n)) for y in range(n))
    part = lambda k, d: struct.pack(">I", len(d)) + k + d + struct.pack(">I", zlib.crc32(k + d))
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", n, n, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


class Server:
    def __init__(self):
        self.t = time.time()
        self.p = subprocess.Popen([exe, "mcp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.n = 0

    def raw(self, line):
        self.p.stdin.write(line.encode() + b"\n")
        self.p.stdin.flush()
        got = self.p.stdout.readline()
        if not got:
            print("SERVER DIED, exit", self.p.wait(), self.p.stderr.read().decode(errors="replace")[-1500:])
            self.__init__()
            return None, 0
        return json.loads(got), len(got)

    def ask(self, method, params=None):
        self.n += 1
        return self.raw(json.dumps({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params or {}}))


s = Server()
hello, _ = s.ask("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})
print(f"initialize: {time.time() - s.t:.2f} s;", json.dumps(hello)[:300])
tools, size = s.ask("tools/list")
print(f"tools/list: {len(tools['result']['tools'])} tools, {size} bytes:", [t["name"] for t in tools["result"]["tools"]])


def use(tool, show=500, **args):
    t = time.time()
    r, size = s.ask("tools/call", {"name": tool, "arguments": args})
    if r is None:
        return None
    if "error" in r:
        print(f"\n== {tool} PROTOCOL ERROR {r['error']}")
        return r
    text = "\n".join(c.get("text", f"[{c['type']}]") for c in r["result"]["content"])
    print(f"\n== {tool} {json.dumps(args)[:200]} [{time.time() - t:.2f} s, {size} bytes{', ERROR' if r['result'].get('isError') else ''}]\n{text[:show]}")
    return text


checker(out + "/checker.png")
use("scene")
use("find", words="unwrap")
use("describe", id="mesh.bevel")
use("run", label="Table", steps=[
    {"op": "data.remove", "args": {"names": ["Cube"]}},
    {"op": "mesh.primitive_cube_add", "args": {"size": 1, "location": [0, 0, 0.75], "scale": [2, 1.2, 0.1]}},
    {"op": "data.set", "args": {"values": {"name": "Top"}}},
    {"op": "object.modifier_add", "args": {"type": "BEVEL"}},
    {"op": "data.set", "args": {"on": "Top", "values": {"modifiers[\"Bevel\"].width": 0.02, "modifiers[\"Bevel\"].segments": 3}}},
] + [step for x in (-0.9, 0.9) for y in (-0.5, 0.5) for step in (
    {"op": "mesh.primitive_cylinder_add", "args": {"vertices": 16, "radius": 0.05, "depth": 0.7, "location": [x, y, 0.35]}},
    {"op": "data.set", "args": {"values": {"name": f"Leg {x} {y}"}}})])
use("run", label="Checker material", steps=[
    {"op": "data.new_shader", "args": {"name": "Checker", "nodes": {
        "Image": {"type": "ShaderNodeTexImage", "settings": {"image": out + "/checker.png"}},
        "BSDF": {"type": "ShaderNodeBsdfPrincipled", "inputs": {"Roughness": 0.4}},
        "Out": {"type": "ShaderNodeOutputMaterial"}}, "links": [["Image", "Color", "BSDF", "Base Color"], ["BSDF", "BSDF", "Out", "Surface"]]}},
    {"op": "data.new", "args": {"kind": "MATERIAL", "name": "Checker"}}])
use("run", op="data.set", args={"on": "Material/Checker", "values": {"node_tree": "Checker"}})
use("run", op="data.set", args={"on": "Mesh/Cube.001", "values": {"materials": ["Checker"]}})  # the old Mesh/Cube is still there, unused
use("run", op="data.set", args={"on": "Scene/Scene", "values": {"render.resolution_x": 640, "render.resolution_y": 400}})
use("run", op="data.set", args={"on": "Camera", "values": {"location": [2.6, -2.4, 2.0]}})
use("read", on="Top", paths=["data", "scale", "modifiers"])
use("scene", 1500)
use("check")
use("look", file=out + "/look.png")
use("run", op="render.render", args={"write_still": True, "filepath": out + "/render.png", "samples": 16, "images": [out + "/checker.png"]})
use("run", op="wm.save_as_mainfile", args={"filepath": out + "/table.blend"})
use("history", action="list")
use("history", action="undo", steps=2)
use("scene", 1500)
use("history", action="redo", steps=2)
print("\n######## bad input")
use("run", op="mesh.primitive_cubes_add")
use("run", op="mesh.primitive_cube_add", args={"sizes": 3})
use("run", op="mesh.primitive_cube_add", args={"size": "big"})
use("run", op="mesh.primitive_uv_sphere_add", args={"segments": 2000000000, "ring_count": 2000000000})
use("run", op="mesh.primitive_uv_sphere_add", args={"segments": -5})
use("run", steps=[{"op": "mesh.primitive_plane_add"}, {"op": "data.set", "args": {"on": "Nobody", "values": {}}}])
use("scene", 300)
use("read", on="Top", paths="locatoin")
use("run", op="wm.open_mainfile", args={"filepath": out + "/checker.png"})
use("run", op="wm.open_mainfile", args={"filepath": out + "/missing.blend"})
use("run", op="wm.save_as_mainfile", args={"filepath": "Q:/nowhere/x.blend"})
use("run", op="data.new_mesh", args={"vertices": [[0, 0, 0]], "faces": [[0, 1, 2]]})
use("run", op="data.set", args={"on": "Mesh/Cube", "values": {"corner_verts": [99, 98]}})
use("run", op="object.modifier_add", args={"type": "NOPE"})
use("look", width=10)
use("nope")
print("\nnot JSON:", s.raw("{bad json")[0])
print("deep JSON:", str(s.raw("[" * 100000)[0])[:300])
print("still alive:", (use("scene", 100) or "")[:0] == "")
s.p.stdin.close()
print("exit", s.p.wait(30), s.p.stderr.read().decode(errors="replace")[-500:])
