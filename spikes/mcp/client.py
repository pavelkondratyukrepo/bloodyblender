"""Stdlib-only MCP stdio test client. Usage: python -I client.py SERVER.EXE OUT_DIR"""
import base64, json, os, queue, statistics as st, struct, subprocess, sys, threading, time

EXE, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
fails = []

class Srv:
    def __init__(self, *extra):
        self.t0 = time.perf_counter()
        self.p = subprocess.Popen([EXE, OUT, *extra], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0)
        self.q, self.raw, self.err, self.n = queue.Queue(), [], [], 0
        self.to = threading.Thread(target=self._out, daemon=True); self.to.start()
        self.te = threading.Thread(target=lambda: self.err.append(self.p.stderr.read()), daemon=True); self.te.start()
    def _out(self):
        f = os.fdopen(os.dup(self.p.stdout.fileno()), "rb", 1 << 20)
        for line in f:
            self.raw.append(line); self.q.put(line)
        self.q.put(None)
    def send_raw(self, b): self.p.stdin.write(b)
    def recv(self, timeout=60):
        l = self.q.get(timeout=timeout)
        if l is None: raise EOFError("server closed stdout")
        return json.loads(l.decode("utf-8"))
    def req(self, method, params=None, timeout=60):
        self.n += 1
        m = {"jsonrpc": "2.0", "id": self.n, "method": method}
        if params is not None: m["params"] = params
        self.send_raw(json.dumps(m, ensure_ascii=False).encode("utf-8") + b"\n")
        r = self.recv(timeout)
        assert r["id"] == self.n, r
        return r
    def tool(self, tool_, /, **a): return self.req("tools/call", {"name": tool_, "arguments": a})
    def init(self):
        r = self.req("initialize", {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})
        cold = (time.perf_counter() - self.t0) * 1000
        self.send_raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
        return r, cold
    def close(self):
        self.p.stdin.close(); t = time.perf_counter(); rc = self.p.wait(20)
        self.to.join(10); self.te.join(10)
        return rc, (time.perf_counter() - t) * 1000

def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail != "" else ""), flush=True)
    if not ok: fails.append(name)

def attempt(name, fn):
    try: fn()
    except Exception as e: check(name, False, f"{type(e).__name__}: {e}")

s = Srv("--debug-tools")
r, cold = s.init()
check("initialize", r["result"]["protocolVersion"] == "2025-11-25" and "tools" in r["result"]["capabilities"], f"{cold:.0f} ms")
check("initialized notification gets no reply; ping works", s.req("ping").get("result") == {})
r = s.req("tools/list"); names = [t["name"] for t in r["result"]["tools"]]
check("tools/list", names == ["scene_summary", "add_primitive", "render_thumbnail", "export_glb"], f"{len(s.raw[-1])} bytes")
r = s.tool("scene_summary")["result"]
check("scene_summary", len(r["structuredContent"]["objects"]) == 3 and json.loads(r["content"][0]["text"]) == r["structuredContent"])

for i, k in enumerate(["cube", "sphere", "cylinder", "cone", "torus", "plane", "monkey"]):
    r = s.tool("add_primitive", kind=k, name=f"P_{k}", size=1.2, location=[(i - 3) * 1.7, 0, 2.5], color=[0.9, 0.2 + i * 0.1, 0.2])["result"]
    check(f"add_primitive {k}", not r.get("isError") and r["structuredContent"]["faces"] > 0, json.dumps(r.get("structuredContent") or r))
uni = "Кровь 血 ñ 🩸 \"q\"\\\n\ttab"
r = s.tool("add_primitive", kind="cube", name=uni)["result"]
check("non-ASCII name echoed", r["structuredContent"]["name"] == uni)
got = [o["name"] for o in s.tool("scene_summary")["result"]["structuredContent"]["objects"]]
check("non-ASCII name stored", uni in got, f"{len(got)} objects")
s.send_raw(b'{"jsonrpc":"2.0","id":"\\u8840","method":"tools/call","params":{"name":"add_primitive","arguments":{"kind":"cube","name":"\\ud83e\\ude78x"}}}\n')
r = s.recv(); check("escaped surrogate pair and string id", r["id"] == "血" and r["result"]["structuredContent"]["name"] == "🩸x")

def render():
    r = s.tool("render_thumbnail", width=640, height=480)["result"]["content"][0]
    b = base64.b64decode(r["data"], validate=True); open(os.path.join(OUT, "thumb.png"), "wb").write(b)
    check("render_thumbnail", r["mimeType"] == "image/png" and b[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", b[16:24]) == (640, 480), f"{len(b)} byte PNG")
attempt("render_thumbnail", render)
def glb():
    r = s.tool("export_glb", file="spike")["result"]
    b = open(os.path.join(OUT, "spike.glb"), "rb").read(); magic, ver, ln, jl, jt = struct.unpack("<IIIII", b[:20])
    j = json.loads(b[20:20 + jl])
    check("export_glb", magic == 0x46546C67 and ver == 2 and ln == len(b) == r["structuredContent"]["bytes"], f"{len(b)} bytes, {len(j['nodes'])} nodes, {len(j['meshes'])} meshes")
    check("export_glb keeps non-ASCII node name", uni in [n.get("name") for n in j["nodes"]])
attempt("export_glb", glb)

def is_err(label, r, word):
    m = r.get("result", {}); check(label, m.get("isError") is True and word in m["content"][0]["text"], json.dumps(m)[:170])
is_err("bad arg: wrong type", s.tool("add_primitive", kind="cube", name=5), "name")
is_err("bad arg: missing field", s.tool("add_primitive", kind="cube"), "name")
is_err("bad arg: unknown field", s.tool("add_primitive", kind="cube", name="z", sise=2), "sise")
is_err("bad arg: unknown kind", s.tool("add_primitive", kind="teapot", name="z"), "teapot")
is_err("bad arg: size 0", s.tool("add_primitive", kind="cube", name="z", size=0), "size")
is_err("bad arg: 2-number location", s.tool("add_primitive", kind="cube", name="z", location=[1, 2]), "location")
is_err("bad arg: duplicate name", s.tool("add_primitive", kind="cube", name="P_cube"), "exists")
is_err("bad arg: width range", s.tool("render_thumbnail", width=99999), "width")
is_err("bad arg: negative width", s.tool("render_thumbnail", width=-5), "width")
is_err("bad arg: path traversal", s.tool("export_glb", file="..\\evil"), "file")
is_err("bad arg: absolute path", s.tool("export_glb", file="C:evil"), "file")
r = s.req("nope/method"); check("unknown method", r.get("error", {}).get("code") == -32601, json.dumps(r))
r = s.tool("nope_tool"); check("unknown tool", r.get("error", {}).get("code") == -32602, json.dumps(r))
r = s.req("tools/call"); check("tools/call without params", r.get("error", {}).get("code") == -32602, json.dumps(r))
for label, b, code in [("malformed JSON", b'{"jsonrpc":"2.0","id":1,', -32700), ("not JSON", b"hello", -32700),
                       ("invalid UTF-8", b'{"jsonrpc":"2.0","id":1,"method":"\xff\xfe"}', -32700),
                       ("no method", b'{"jsonrpc":"2.0","id":1}', -32600), ("batch array", b'[{"jsonrpc":"2.0","id":1,"method":"ping"}]', -32600),
                       ("deep nesting", b"[" * 100000, None)]:
    def f():
        s.send_raw(b + b"\n"); r = s.recv(); c = r.get("error", {}).get("code"); check(label, c == code if code else c is not None, json.dumps(r))
    attempt(label, f)
s.send_raw(b'\r\n\n'); s.send_raw(b'{"jsonrpc":"2.0","id":77,"method":"ping"}\r\n')
check("blank lines skipped, CRLF accepted", s.recv()["id"] == 77)
s.send_raw(b'{"jsonrpc":"2.0","id":78,"me'); time.sleep(0.2); s.send_raw(b'thod":"ping"}\n{"jsonrpc":"2.0","id":79,"method":"ping"}\n')
check("split write, then two messages in one write", [s.recv()["id"], s.recv()["id"]] == [78, 79])
r = s.req("tools/call", {"name": "add_primitive", "arguments": {"kind": "cube", "name": "N" * 5_000_000}})
check("5 MB request", len(r["result"]["structuredContent"]["name"]) == 5_000_000, f"{len(s.raw[-1])} byte reply")
def big():
    ts = []
    for _ in range(5):
        t = time.perf_counter(); r = s.tool("debug_blob", bytes=5_000_000); ts.append((time.perf_counter() - t) * 1000)
    x = r["result"]["content"][0]["text"]
    check("5 MB response", x == ("abcdefghijklmnopqrstuvwxyz" * 192308)[:5_000_000], f"median {st.median(ts):.1f} ms incl. client JSON parse")
attempt("5 MB response", big)
check("alive after all errors", s.req("ping").get("result") == {})
rc, ms = s.close()
check("clean exit on EOF", rc == 0, f"rc {rc}, {ms:.0f} ms")
ok = all(l.endswith(b"\n") and not l.endswith(b"\r\n") and json.loads(l).get("jsonrpc") == "2.0" for l in s.raw)
check("stdout holds only JSON-RPC lines", ok, f"{len(s.raw)} lines")
check("stderr empty", s.err == [b""], s.err[0][:200] if s.err else "none")

s = Srv(); s.init(); s.send_raw(b'{"jsonrpc":"2.0","id":2,"method":"ping"}'); rc, ms = s.close()
check("EOF mid-line: exits", rc == 0, f"rc {rc}, replied {len(s.raw) == 2}")
s = Srv(); s.init(); 
try: s.p.stdin.write(b"x" * 17_000_000)
except OSError as e: print("  server hung up mid-write:", e)
try: rc = s.p.wait(10)
except subprocess.TimeoutExpired: rc = None
check("over-long line: stops with an error, does not hang", rc == 2, f"rc {rc}")
if rc is None: s.p.kill()

cold = []
for _ in range(20):
    s = Srv(); cold.append(s.init()[1]); s.close()
print(f"cold start to initialize reply, 20 runs: median {st.median(cold):.1f} ms, min {min(cold):.1f}, max {max(cold):.1f}")
s = Srv(); s.init()
def bench(label, n, f):
    ts = []
    for _ in range(n):
        t = time.perf_counter(); f(); ts.append((time.perf_counter() - t) * 1000)
    ts.sort(); print(f"{label}, {n} calls: median {st.median(ts):.2f} ms, p95 {ts[int(n * .95)]:.2f}, max {ts[-1]:.2f}", flush=True)
c = iter(range(10**6))
bench("ping", 500, lambda: s.req("ping"))
bench("tools/list", 200, lambda: s.req("tools/list"))
bench("scene_summary (3 objects)", 200, lambda: s.tool("scene_summary"))
bench("render_thumbnail 512x384", 20, lambda: s.tool("render_thumbnail"))
bench("add_primitive cube", 200, lambda: s.tool("add_primitive", kind="cube", name=f"b{next(c)}", location=[next(c) % 9, 0, 0]))
bench("scene_summary (203 objects)", 50, lambda: s.tool("scene_summary")); print("  reply bytes", len(s.raw[-1]))
bench("export_glb (201 meshes)", 20, lambda: s.tool("export_glb", file="bench"))
bench("render_thumbnail 512x384 (203 objects)", 10, lambda: s.tool("render_thumbnail"))
s.close()
print("FAILED:", fails if fails else "none")
