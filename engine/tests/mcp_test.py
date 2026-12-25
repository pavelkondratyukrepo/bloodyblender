"""Drives the real server over MCP: normal use, malformed input, and crashes at every awkward moment.

    python tests/mcp_test.py path/to/bloody.exe [part ...]
"""
import json
import pathlib
import random
import sys
import tempfile
import threading
import time

from client import Client, Gone

EXE = sys.argv[1]
TMP = pathlib.Path(tempfile.mkdtemp(prefix="bloody-mcp-"))


def box(name, **more):
    return {"op": "add_box", "name": name, **more}


def test_handshake_and_help():
    c = Client(EXE, TMP / "help")
    r = c.request("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}})["result"]
    assert r["protocolVersion"] == "2025-06-18" and "query" in r["instructions"]
    c.send_raw(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
    listed = c.request("tools/list")["result"]["tools"]
    assert [t["name"] for t in listed] == ["find_ops", "describe_op", "run", "query", "check", "history"]
    size = len(json.dumps(listed))
    every = [o["op"] for o in c.ok("find_ops")["ops"]]
    assert len(every) == 8
    assert c.ok("find_ops", query="copy in a circle")["ops"][0]["op"] == "radial_array"
    assert c.ok("find_ops", query="save a file")["ops"][0]["op"] == "export_glb"
    assert c.ok("find_ops", query="zzz")["ops"] == []
    described = c.ok("describe_op", ops=every)["ops"]
    assert [d["op"] for d in described] == every
    for d in described:  # every example works as written, and uses only described parameters
        assert set(d["example"]) <= set(d["params"]["properties"])
        assert set(d["params"]["required"]) <= set(d["example"])
        if d["op"] != "delete":
            c.run(d["example"])
    c.run(next(d["example"] for d in described if d["op"] == "delete"))
    assert c.close() == 0
    return f"tool list is {size} bytes, all {len(every)} examples run"


def test_malformed_input():
    c = Client(EXE, TMP / "malformed")
    c.run(box("a"))
    start = c.ok("query")["scene_hash"]
    pid = c.engine_pid()

    def refused(data, code=None):
        c.send_raw(data + b"\n")
        r = c.read()
        assert "error" in r and (code is None or r["error"]["code"] == code), (data[:80], r)

    def call(args):
        return b'{"jsonrpc":"2.0","id":1,"method":"tools/call","params":' + args + b"}"

    refused(b"hello", -32700)
    refused(b"{", -32700)
    refused(b'{"jsonrpc":"2.0","id":1,"method":', -32700)
    refused(b"\xff\xfe\x00\x01")
    refused(b"\x00")
    refused(b"[]")
    refused(b"42")
    refused(b"null")
    refused(b'{"jsonrpc":"2.0","id":1}')
    refused(b'{"jsonrpc":"2.0","id":1,"method":7}')
    refused(b'{"jsonrpc":"2.0","id":1,"method":"nope"}', -32601)
    refused(b"[" * 100_000)
    refused(b'{"a":' * 100_000)
    refused(call(b'{"name":"nope","arguments":{}}'), -32602)
    refused(call(b'{"name":5}'), -32602)
    refused(call(b"[]"), -32602)
    refused(b'{"jsonrpc":"2.0","id":1,"method":"tools/call"}', -32602)
    refused(b"x" * (17 << 20), -32600)
    refused(b'{"jsonrpc":"2.0","id":1,"method":"ping","params":"' + b"x" * (40 << 20) + b'"}', -32600)

    # Tool calls that are valid JSON-RPC but wrong inside get a tool error the model can read.
    def tool_error(args, code):
        c.send_raw(call(args) + b"\n")
        failed, reply = c.unpack(c.read())
        assert failed and reply["error"]["code"] == code, (args[:80], reply)

    tool_error(b'{"name":"run"}', "missing_param")
    tool_error(b'{"name":"run","arguments":[]}', "wrong_type")
    tool_error(b'{"name":"run","arguments":null}', "wrong_type")
    tool_error(b'{"name":"run","arguments":{"ops":{}}}', "wrong_type")
    tool_error(b'{"name":"run","arguments":{"ops":[null]}}', "wrong_type")
    tool_error(b'{"name":"run","arguments":{"ops":[[]]}}', "wrong_type")
    tool_error(b'{"name":"run","arguments":{"ops":[]}}', "bad_request")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"add_box","name":"\\u0000"}]}}', "bad_name")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"add_box","name":"b","size_m":[1,1,1e400]}]}}', "out_of_range")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"add_box","name":"b","size_m":[1,1,-0]}]}}', "out_of_range")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"add_cylinder","name":"b","sides":99999999999999999999999999}]}}', "out_of_range")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"add_box","name":"' + b"n" * 1_000_000 + b'"}]}}', "bad_name")
    tool_error(b'{"name":"run","arguments":{"ops":[' + b",".join([b"{}"] * 10_001) + b"]}}", "bad_request")
    tool_error(b'{"name":"run","arguments":{"ops":[{"op":"delete","target":"a"}],"if_revision":0}}', "revision_conflict")
    tool_error(b'{"name":"query","arguments":{"wat":1}}', "unknown_param")
    tool_error(b'{"name":"query","arguments":{"what":"object"}}', "missing_param")
    tool_error(b'{"name":"history","arguments":{"action":"undo","revision":99}}', "bad_revision")
    tool_error(b'{"name":"describe_op","arguments":{"ops":["add_bx"]}}', "unknown_op")

    # Odd but allowed: blank lines, CRLF, text ids, a lone surrogate, names in other scripts.
    c.send_raw(b"\n\r\n" + b'{"jsonrpc":"2.0","id":"x\\n","method":"ping"}\r\n')
    assert c.read() == {"jsonrpc": "2.0", "id": "x\n", "result": {}}
    c.send_raw(call(b'{"name":"run","arguments":{"dry_run":true,"ops":[{"op":"add_box","name":"\\ud800"}]}}') + b"\n")
    c.read()
    assert c.run(box("Säule 柱"), dry_run=True)["created"][0]["name"] == "Säule 柱"

    now = c.ok("query")
    assert now["scene_hash"] == start and now["revision"] == 1
    assert c.pids == [pid], "malformed input must not stop the engine"
    assert c.close() == 0
    return "37 malformed inputs refused by one engine process, scene unchanged"


def test_random_bytes():
    """Damaged copies of valid requests must never stop the engine or change the scene unannounced."""
    rng = random.Random(7)
    c = Client(EXE, TMP / "fuzz")
    c.run(box("a"), {"op": "add_cylinder", "name": "b", "parent": "a"})
    pid = c.engine_pid()
    seeds = [
        {"name": "run", "arguments": {"dry_run": True, "ops": [box("n", size_m=[1, 2, 3], rotation_deg=[1, 2, 3], parent="a")]}},
        {"name": "run", "arguments": {"dry_run": True, "ops": [{"op": "extrude", "target": "a", "faces": "top | normal:+x & !max:z", "distance_m": 0.5}]}},
        {"name": "run", "arguments": {"dry_run": True, "ops": [{"op": "radial_array", "target": "#1.1", "count": 5, "axis": "x"}]}},
        {"name": "query", "arguments": {"what": "list", "limit": 3, "offset": 1, "name_contains": "a"}},
        {"name": "history", "arguments": {"action": "compare", "revision": 0, "to_revision": 1}},
        {"name": "check", "arguments": {"target": "b"}},
    ]
    n = 3000
    for i in range(n):
        body = bytearray(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": rng.choice(seeds)}).encode())
        for _ in range(rng.randint(1, 4)):
            at = rng.randrange(len(body))
            what = rng.randrange(4)
            if what == 0:
                body[at] = rng.randrange(256)
            elif what == 1:
                del body[at : at + rng.randint(1, 8)]
            elif what == 2:
                body[at:at] = rng.choice([b"-", b"9", b"e308", b"\\u0000", b"{", b"]", b'"', b"null", b"1e-400", b"#", b"!", b"&"])
            else:
                body[at : at + 1] = body[at : at + 1] * rng.randint(2, 30)
        body = bytes(body).replace(b"\n", b" ").replace(b"\r", b" ")
        c.send_raw(body + b'\n{"jsonrpc":"2.0","id":"mark","method":"ping"}\n')
        while c.read()["id"] != "mark":
            pass
    # A damaged request can still be a valid one that changes something; if so, history shows it.
    now = c.ok("query")
    assert now["revision"] == c.ok("history")["revision"]
    assert c.ok("check")["ok"]
    assert c.pids == [pid], c.log
    assert c.close() == 0
    return f"{n} damaged requests, engine never stopped"


def test_transactions():
    c = Client(EXE, TMP / "transactions")
    r1 = c.run(box("a"), box("b", parent="a", location_m=[3, 0, 0]), label="two boxes")
    assert r1["status"] == "committed" and r1["revision"] == 1 and len(r1["created"]) == 2
    e = c.bad("not_found", "run", ops=[box("c"), {"op": "delete", "target": "bb"}])
    assert e["op_index"] == 1 and e["op"] == "delete" and e["param"] == "target" and "b" in e["hint"]
    assert c.ok("query")["scene_hash"] == r1["scene_hash"]
    dry = c.run({"op": "delete", "target": "a", "children": "delete"}, dry_run=True)
    assert dry["status"] == "dry_run" and sorted(dry["deleted"]) == ["a", "b"] and dry["revision"] == 1
    assert c.ok("query")["scene_hash"] == r1["scene_hash"]
    r2 = c.run({"op": "extrude", "target": "a", "faces": "top", "distance_m": 1}, if_revision=1)
    assert r2["changed"][0]["mesh_volume_m3"] == [8, 12] and r2["changed"][0]["faces"] == [6, 10], r2
    # The child hangs on the parent's transform, not on its mesh, so only one object is worked out again.
    assert r2["objects_reevaluated"] == 1
    assert c.run({"op": "transform", "target": "a", "location_m": [0, 0, 0]})["status"] == "unchanged"
    c.bad("revision_conflict", "run", ops=[box("d")], if_revision=1)
    u = c.ok("history", action="undo", revision=1)
    assert u["revision"] == 3 and u["same_as_revision"] == 1 and u["scene_hash"] == r1["scene_hash"]
    assert u["stored_bytes"] == 0
    assert c.ok("history", action="compare", revision=1, to_revision=3)["same"]
    d = c.ok("history", action="compare", revision=0)
    assert [o["name"] for o in d["created"]] == ["a", "b"]
    empty = c.ok("history", action="undo", revision=0)
    assert empty["deleted"] == ["a", "b"] and c.ok("query")["objects"] == 0
    c.bad("stale_handle", "query", what="object", target=r1["created"][0]["handle"])
    c.ok("history", action="undo", revision=1)
    assert c.ok("query", what="object", target=r1["created"][0]["handle"])["name"] == "a"
    seen = c.ok("query", what="object", target="b")
    assert seen["parent"] == "a" and seen["in_scene"]["volume_m3"] == 8 and seen["face_tags"]["top"] == 1
    assert c.ok("check", target="b")["ok"]
    assert [r["revision"] for r in c.ok("history", limit=2)["revisions"]] == [5, 4]
    assert c.close() == 0
    # The same project opened again is the same scene, with its history.
    c = Client(EXE, TMP / "transactions")
    assert c.ok("query")["scene_hash"] == r1["scene_hash"] and c.ok("query")["revision"] == 5
    assert c.ok("history", action="undo", revision=2)["scene_hash"] == r2["scene_hash"]
    assert c.close() == 0
    return "run, dry run, conflict, undo, compare, reopen"


def test_files():
    out = TMP / "files-out"
    c = Client(EXE, TMP / "files", out)
    c.bad("nothing_selected", "run", ops=[{"op": "export_glb", "file": "a.glb"}])
    r = c.run(box("a"), {"op": "export_glb", "file": "a.glb"})
    assert (out / "a.glb").stat().st_size == r["file"]["bytes"] and r["file"]["tris"] == 12
    first = (out / "a.glb").read_bytes()
    # Refused, and the box that came with it is not kept either.
    c.bad("file_exists", "run", ops=[box("b"), {"op": "export_glb", "file": "a.glb"}])
    c.bad("file_exists", "run", ops=[{"op": "export_glb", "file": "a.glb"}], dry_run=True)
    assert c.ok("query")["objects"] == 1 and (out / "a.glb").read_bytes() == first
    c.run(box("b"), {"op": "export_glb", "file": "b.glb"}, dry_run=True)
    assert not (out / "b.glb").exists()
    r = c.run(box("b"), {"op": "export_glb", "file": "a.glb", "overwrite": True})
    assert r["file"]["tris"] == 24 and (out / "a.glb").read_bytes() != first
    assert c.run({"op": "export_glb", "file": "c.glb"})["status"] == "unchanged"
    assert (out / "c.glb").read_bytes() == (out / "a.glb").read_bytes()
    (out / "folder.glb").mkdir()
    failed, _ = c.tool("run", ops=[box("z"), {"op": "export_glb", "file": "folder.glb", "overwrite": True}])
    assert failed and c.ok("query")["objects"] == 2
    e = c.bad("precision_loss", "run", ops=[
        {"op": "add_cylinder", "name": "thin", "radius_m": 0.0001, "height_m": 1, "sides": 1024},
        {"op": "extrude", "target": "thin", "faces": "top", "distance_m": 0.0001},
        {"op": "extrude", "target": "thin", "faces": "top", "distance_m": 100000},
        {"op": "extrude", "target": "thin", "faces": "top", "distance_m": 0.0001},
        {"op": "export_glb", "file": "d.glb"}])
    assert "merge" in e["message"]
    assert sorted(p.name for p in out.iterdir()) == ["a.glb", "b.glb", "c.glb", "folder.glb"][:1] + ["c.glb", "folder.glb"]
    assert c.close() == 0
    return "export, no overwrite by default, failed exports leave nothing"


def test_crash_points():
    """Stops the engine at each stage of saving a run, using the server's own test switch."""
    said = []
    for kind in ["op", "before_journal", "torn_journal", "after_journal"]:
        project = TMP / ("crash-" + kind)
        # The first two runs have 1 operation each; the third is stopped.
        c = Client(EXE, project, crash=f"{kind}:{4 if kind == 'op' else 3}")
        hashes = [c.run(box("a"))["scene_hash"], c.run(box("b"))["scene_hash"]]
        failed, r = c.tool("run", ops=[box("c"), box("d")])
        assert len(c.pids) == 2 and any("the engine stopped" in line for line in c.log), c.log
        now = c.ok("query")
        if kind == "after_journal":
            assert not failed and r["status"] == "committed" and r["revision"] == 3, r
            assert now["objects"] == 4 and now["revision"] == 3 and now["scene_hash"] == r["scene_hash"]
        else:
            assert failed and r["error"]["code"] == "engine_stopped", r
            assert now["objects"] == 2 and now["revision"] == 2 and now["scene_hash"] == hashes[1]
            assert r["error"]["op"] == "add_box" and r["error"]["op_index"] == 1, r
        assert "notice" in now
        after = c.run(box("e"))
        assert c.close() == 0
        c = Client(EXE, project)
        assert c.ok("query")["scene_hash"] == after["scene_hash"] and "notice" not in c.ok("query")
        assert c.close() == 0
        said.append(kind)
    return ", ".join(said)


def test_killed_in_the_middle():
    """Ends the engine from outside at random moments while it works. Every confirmed run must stay."""
    rng = random.Random(3)
    c = Client(EXE, TMP / "killed")
    c.ok("query")
    confirmed, lost, kills, work = [], 0, 0, 0
    for i in range(24):
        heavy = [{"op": "add_uv_sphere", "name": f"s{i}_{k}", "segments": 512, "rings": 256} for k in range(4)]
        ops = [box(f"b{i}")] + heavy + [{"op": "delete", "target": h["name"]} for h in heavy]
        timer = None
        if i % 2:  # somewhere within the time the run before it took
            timer = threading.Timer(rng.random() * work, c.kill_engine)
            timer.start()
        t = time.time()
        failed, r = c.tool("run", ops=ops)
        work = time.time() - t
        if timer:
            timer.join()
            kills += 1
        if failed:
            assert r["error"]["code"] == "engine_stopped", r
            lost += 1
        else:
            confirmed.append((f"b{i}", r["revision"], r["scene_hash"]))
        now = c.ok("query")
        assert now["scene_hash"] == confirmed[-1][2] and now["revision"] == confirmed[-1][1]
        assert now["objects"] == len(confirmed), (now, confirmed)
    names = [o["name"] for o in c.ok("query", what="list")["objects"]]
    assert names == [x[0] for x in confirmed]
    assert lost > 0, "no kill landed in the middle of a run, so this proved nothing"
    # Now end both processes at once in the middle of a run, and open the project afresh.
    heavy = [{"op": "add_uv_sphere", "name": f"z{k}", "segments": 1000, "rings": 500} for k in range(20)]
    c.send("tools/call", {"name": "run", "arguments": {"ops": heavy}})
    time.sleep(0.15)
    c.kill_all()
    c = Client(EXE, TMP / "killed")
    now = c.ok("query")
    assert now["scene_hash"] == confirmed[-1][2], "the unconfirmed run must be gone and the rest kept"
    assert "notice" in now, now
    note = now["notice"]
    for name, rev, scene_hash in confirmed[::5]:  # and history still goes back to each of them
        assert c.ok("history", action="undo", revision=rev)["scene_hash"] == scene_hash
    assert c.close() == 0
    return f"{kills} kills, {lost} in the middle of a run, {len(confirmed)} confirmed runs all kept; {note!r}"


def test_damaged_journal():
    project = TMP / "damaged"
    c = Client(EXE, project)
    hashes = [c.run(box(f"b{i}"))["scene_hash"] for i in range(4)]
    assert c.close() == 0
    log = project / "journal.log"
    good = log.read_bytes()
    # A cut anywhere in the last line loses that line only. (It cannot happen to a confirmed run.)
    last = good[:-1].rfind(b"\n") + 1
    for cut in (last + 1, (last + len(good)) // 2, len(good) - 1):
        log.write_bytes(good[:cut])
        c = Client(EXE, project)
        assert c.ok("query")["scene_hash"] == hashes[2]
        assert c.close() == 0
    # Damage to a finished line is refused, never guessed around, and the file is left alone.
    for at in (3, last - 20, len(good) - 20):
        bad = bytearray(good)
        bad[at] ^= 1
        log.write_bytes(bad)
        c = Client(EXE, project)
        e = c.bad("engine_stopped", "query")
        assert "damaged" in e["message"], e
        assert "error" in c.request("initialize", {})
        assert log.read_bytes() == bad
        # Repairing the file is enough; the server need not be restarted.
        log.write_bytes(good)
        c.tool("query")
        assert c.ok("query")["scene_hash"] == hashes[3]
        assert c.close() == 0
    return "3 cuts recovered, 3 damaged files refused"


def test_one_owner():
    a = Client(EXE, TMP / "owner")
    a.run(box("a"))
    b = Client(EXE, TMP / "owner")
    e = b.bad("engine_stopped", "query")
    assert "another engine" in e["message"]
    assert a.ok("query")["objects"] == 1
    a.close()
    b.tool("query")
    assert b.ok("query")["objects"] == 1
    b.close()
    return "a second server on the same project is refused until the first closes"


if __name__ == "__main__":
    wanted = sys.argv[2:]
    tests = [(n[5:], f) for n, f in list(globals().items()) if n.startswith("test_") and (not wanted or n[5:] in wanted)]
    failures = 0
    for name, f in tests:
        t = time.time()
        try:
            said = f()
            print(f"pass  {name}: {said} ({time.time() - t:.1f} s)", flush=True)
        except Exception as e:
            failures += 1
            import traceback

            print(f"FAIL  {name}: {type(e).__name__}: {str(e)[:1500]}", flush=True)
            traceback.print_exc(limit=-3)
    print(f"{len(tests) - failures} of {len(tests)} passed")
    sys.exit(1 if failures else 0)
