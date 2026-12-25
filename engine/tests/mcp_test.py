"""Drives the real server over MCP: normal use, malformed input, and crashes at every awkward moment.

    python tests/mcp_test.py path/to/bloody.exe [part ...]
"""
import collections
import json
import pathlib
import os
import random
import shutil
import struct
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
    assert u["mesh_bytes_added"] == 0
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
    assert c.run({"op": "export_glb", "file": "c.glb"})["status"] == "exported"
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
    assert sorted(p.name for p in out.iterdir()) == ["a.glb", "c.glb", "folder.glb"]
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
        assert sum(x["run_id"] != "" for x in c.ok("history")["revisions"] if x["revision"]) == now["revision"]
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
    # A cut loses the runs behind it. They were confirmed, so every reply says so until the next change.
    last = good[:-1].rfind(b"\n") + 1
    for cut in (last, last + 1, (last + len(good)) // 2, len(good) - 1):
        log.write_bytes(good[:cut])
        for _ in range(2):  # also when nobody read the first notice
            c = Client(EXE, project)
            now = c.ok("query")
            assert now["scene_hash"] == hashes[2] and "saved runs are missing" in now["notice"], now
            assert all("notice" in c.ok(t) for t in ("check", "history")) and any("missing" in x for x in c.log)
            assert c.close() == 0
        if cut > last:
            assert (project / f"journal.cut-{last}").read_bytes() == good[last:cut]
    c = Client(EXE, project)
    assert "notice" in c.run(box("next")) and "notice" not in c.ok("query")
    assert c.close() == 0
    c = Client(EXE, project)
    assert "notice" not in c.ok("query") and c.close() == 0
    log.write_bytes(good)
    # Losing the whole file is no different.
    log.unlink()
    c = Client(EXE, project)
    assert "saved runs are missing" in c.ok("query")["notice"] and c.close() == 0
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
    return "5 cuts reported, 3 damaged files refused"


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


def test_temporary_objects():
    """Objects made and deleted in one run use up handles; the project must open again all the same."""
    c = Client(EXE, TMP / "temporary")
    r = c.run(box("tmp"), {"op": "delete", "target": "tmp"})
    assert r["status"] == "unchanged" and r["revision"] == 0
    first = c.run(box("a"))
    assert first["created"][0]["handle"] == "#0.1"
    c.run({"op": "delete", "target": "a"}, box("a"), {"op": "delete", "target": "a"}, box("b"), {"op": "delete", "target": "b"}, box("a"))
    c.run(box("t1"), box("t2"), {"op": "delete", "target": "t1"}, {"op": "delete", "target": "t2"}, {"op": "export_glb", "file": "t.glb"})
    last = c.run(box("c"), box("d"))
    assert c.close() == 0
    c = Client(EXE, TMP / "temporary")
    assert c.ok("query")["scene_hash"] == last["scene_hash"]
    assert c.close() == 0

    # The same at random, against what this test remembers, opening the project again and again.
    rng = random.Random(11)
    c = Client(EXE, TMP / "temporary-random")
    alive, rev, opened = {}, 0, 0
    for i in range(120):
        want, ops = dict(alive), []
        for k in range(rng.randint(1, 4)):
            if want and rng.random() < 0.5:
                name = rng.choice(sorted(want))
                ops.append({"op": "delete", "target": name})
                del want[name]
            else:
                name, x = rng.choice("abcdefgh") + str(rng.randrange(3)), rng.randrange(100)
                if name not in want:
                    ops.append(box(name, location_m=[x, 0, 0]))
                    want[name] = x
        if not ops:
            continue
        dry = rng.random() < 0.2
        r = c.run(*ops, dry_run=dry)
        if not dry:
            rev = r["revision"]
            alive = want
        if rng.random() < 0.25:
            assert c.close() == 0
            c = Client(EXE, TMP / "temporary-random")
            opened += 1
        now = c.ok("query", what="list", limit=100)
        assert now["revision"] == rev
        assert {o["name"]: o["min_m"][0] + 1 for o in now["objects"]} == alive, (now, alive)
        assert c.ok("check")["ok"] == bool(alive)
    assert c.close() == 0
    return f"{rev} runs with temporary objects, reopened {opened} times"


def test_saved_but_stuck():
    """The engine saves a run, stops, and cannot open the project again."""
    def session(name, spoil):
        project = TMP / ("stuck-" + name)
        c = Client(EXE, project, crash="after_journal:2")
        c.run(box("a"))
        done = threading.Event()

        def watch():  # a second program that spoils the project the moment the run is saved
            log = project / "journal.log"
            while b'"b"' not in log.read_bytes():
                pass
            spoil(log)
            done.set()

        t = threading.Thread(target=watch)
        t.start()
        got = c.tool("run", ops=[box("b")])
        t.join(30)
        return project, c, got

    # The first record is damaged, so the project cannot be opened, but the saved run can be read.
    def damage(log):
        with open(log, "r+b") as f:
            f.seek(12)
            f.write(b"#")

    tries = 0
    while True:  # the watcher has to be quicker than the restart
        tries += 1
        project, c, (failed, r) = session(f"damaged{tries}", damage)
        if "cannot start again" in json.dumps(r):
            break
        assert tries < 20, r
        c.close()
    assert not failed and r["status"] == "committed" and r["revision"] == 2 and "Do not run it again" in r["notice"], r
    c.close()

    # The journal is gone altogether: nobody can know, and the reply must say that.
    c = Client(EXE, TMP / "stuck-gone")
    c.run(box("a"))
    log = TMP / "stuck-gone" / "journal.log"
    timer = threading.Timer(0.5, c.kill_engine)
    heavy = [{"op": "add_uv_sphere", "name": f"z{k}", "segments": 1000, "rings": 500} for k in range(20)]
    want = c.send("tools/call", {"name": "run", "arguments": {"ops": heavy}})
    shutil.copy(log, str(log) + ".keep")
    os.remove(log)
    log.mkdir()
    timer.start()
    failed, r = c.unpack(c.read())
    assert failed and "not known whether this request was saved" in r["error"]["message"] and "run_id" in r["error"]["hint"], r
    timer.join()
    log.rmdir()
    os.replace(str(log) + ".keep", log)
    c.tool("query")
    assert c.ok("query")["objects"] == 1
    c.close()

    # The program file itself is gone: the open request still gets an answer.
    folder = TMP / "moved"
    folder.mkdir()
    exe = folder / pathlib.Path(EXE).name
    shutil.copy(EXE, exe)
    c = Client(str(exe), TMP / "stuck-exe")
    c.run(box("a"))
    os.rename(exe, folder / "away")
    c.kill_engine()
    failed, r = c.tool("query")
    assert failed and "could not start" in r["error"]["message"], r
    os.rename(folder / "away", exe)
    c.tool("query")
    assert c.ok("query")["objects"] == 1
    assert c.close() == 0
    return f"saved, unknown and not saved are told apart (attempt {tries})"


def test_changed_meanwhile():
    """While the engine is down, another program changes the project: nothing is sent twice."""
    a = Client(EXE, TMP / "meanwhile")
    a.run(box("a"))
    a.kill_engine()
    time.sleep(0.3)
    b = Client(EXE, TMP / "meanwhile")
    b.run({"op": "delete", "target": "a"}, box("other"))
    assert b.close() == 0
    e = a.bad("engine_stopped", "run", ops=[box("c")])
    assert "another program changed the project" in e["message"], e
    assert a.ok("query")["objects"] == 1 and a.run(box("c"))["revision"] == 3
    assert a.close() == 0
    return "refused with the reason"


def test_failing_disk():
    """A write to the journal that fails must leave the project as it was, now and after a restart."""
    out = TMP / "failing-out"
    for kind in ["short_journal", "stuck_journal"]:
        for after in ["shorter", "nothing"]:
            project = TMP / f"{kind}-{after}"
            c = Client(EXE, project, out, crash=f"{kind}:2")
            one = c.run(box("a"), {"op": "export_glb", "file": "x.glb", "overwrite": True})
            old = (out / "x.glb").read_bytes()
            e = c.bad("write_failed", "run", ops=[box("bbbbbbbbbbbbbbbbbbbbbbbb"), box("cccccccccccccccc"), {"op": "export_glb", "file": "x.glb", "overwrite": True}])
            assert (out / "x.glb").read_bytes() == old, "a run that failed must not touch the old file"
            assert [p.name for p in out.iterdir()] == ["x.glb"]
            now = c.ok("query")
            assert now["scene_hash"] == one["scene_hash"] and now["revision"] == 1
            if after == "shorter":
                now = c.run(box("d"))
            size = (project / "journal.log").stat().st_size
            assert c.close() == 0
            c = Client(EXE, project, out)
            again = c.ok("query")
            if kind == "stuck_journal" and after == "nothing":
                # This is the case the error warns about.
                assert "may be back after a restart" in e["message"] and again["objects"] == 3
            else:
                assert again["scene_hash"] == now["scene_hash"] and "notice" not in again, again
                assert (project / "journal.log").stat().st_size == size
            assert c.close() == 0
    return "journal cut back, old export kept, a line that stays behind is announced"


def test_export_names():
    """Exports never touch files that are not theirs, and a stop between saving and moving is repaired."""
    out = TMP / "names-out"
    out.mkdir()
    (out / "x.glb.part").write_bytes(b"mine")
    (out / "elsewhere").write_bytes(b"also mine")
    os.link(out / "elsewhere", out / "y.glb.part")
    c = Client(EXE, TMP / "names", out, crash="after_journal:2")
    c.run(box("a"), {"op": "export_glb", "file": "x.glb"})
    r = c.run(box("b"), {"op": "export_glb", "file": "y.glb"})  # the engine stops before the file is in place
    assert len(c.pids) == 2 and "put in place" in r["notice"], r
    assert (out / "y.glb").read_bytes()[:4] == b"glTF" and (out / "y.glb").stat().st_size > (out / "x.glb").stat().st_size
    assert (out / "x.glb.part").read_bytes() == b"mine" and (out / "elsewhere").read_bytes() == b"also mine"
    assert sorted(p.name for p in out.iterdir()) == ["elsewhere", "x.glb", "x.glb.part", "y.glb", "y.glb.part"]
    assert c.close() == 0
    # Stopped before saving: no new file, no leftover, and the old one is untouched.
    old = (out / "x.glb").read_bytes()
    c = Client(EXE, TMP / "names", out, crash="before_journal:1")
    e = c.bad("engine_stopped", "run", ops=[box("c"), {"op": "export_glb", "file": "x.glb", "overwrite": True}])
    assert (out / "x.glb").read_bytes() == old and c.ok("query")["objects"] == 2
    assert sorted(p.name for p in out.iterdir()) == ["elsewhere", "x.glb", "x.glb.part", "y.glb", "y.glb.part"]
    assert c.close() == 0
    return "other files untouched, interrupted export finished or removed"


def test_journal_swapped():
    """The lock and the journal are one file, so no file can be removed to let a second engine in."""
    project = TMP / "swapped"
    a = Client(EXE, project)
    one = a.run(box("a"))
    for p in list(project.iterdir()):
        if p.name not in ("journal.log", "exports"):
            try:
                p.unlink()
            except OSError:
                pass
    b = Client(EXE, project)
    assert "another engine" in b.bad("engine_stopped", "query")["message"]
    b.close()
    # The journal itself moved away: nothing more is saved, and that is said each time.
    log = project / "journal.log"
    try:
        os.rename(log, project / "away")
    except OSError:
        a.close()
        return "nothing can be removed or moved while in use"
    for _ in range(2):
        e = a.bad("write_failed", "run", ops=[box("b")])
        assert "moved, deleted or replaced" in e["message"], e
    b = Client(EXE, project)  # starts a journal of its own
    b.ok("query")
    a.bad("write_failed", "run", ops=[box("b")])
    assert b.close() == 0
    os.replace(project / "away", log)
    two = a.run(box("b"))
    assert two["revision"] == 2
    with open(log, "ab") as f:
        f.write(b"extra")
    assert "changed by another program" in a.bad("write_failed", "run", ops=[box("c")])["message"]
    a.close()
    b = Client(EXE, project)
    assert b.ok("query")["scene_hash"] == two["scene_hash"]
    b.close()
    return "a moved, replaced or edited journal stops saving"


def rectangles(path):
    """The faces of an exported mesh made of axis-aligned rectangles, in whole steps, or None."""
    data = path.read_bytes()
    n = struct.unpack_from("<I", data, 12)[0]
    doc, blob = json.loads(data[20 : 20 + n]), data[28 + n :]
    prim = doc["meshes"][0]["primitives"][0]

    def read(i, fmt, width):
        a = doc["accessors"][i]
        at = doc["bufferViews"][a["bufferView"]]["byteOffset"] + a.get("byteOffset", 0)
        flat = struct.unpack_from("<%d%s" % (a["count"] * width, fmt), blob, at)
        return [flat[k : k + width] for k in range(0, len(flat), width)]

    pos = [tuple(2 * x for x in p) for p in read(prim["attributes"]["POSITION"], "f", 3)]
    flat = [i for (i,) in read(prim["indices"], "I", 1)]
    tris = [flat[k : k + 3] for k in range(0, len(flat), 3)]
    out = []
    for a, b in zip(tris[::2], tris[1::2]):
        points = [pos[i] for i in a + b]
        if len(set(a) | set(b)) != 4 or any(x != int(x) for p in points for x in p):
            return None
        lo = [int(min(p[k] for p in points)) for k in range(3)]
        hi = [int(max(p[k] for p in points)) for k in range(3)]
        flat = [k for k in range(3) if lo[k] == hi[k]]
        corners = {tuple(p) for p in points}
        if len(flat) != 1 or len(corners) != 4 or any(p[k] not in (lo[k], hi[k]) for p in corners for k in range(3)):
            return None
        out.append((flat[0], lo, hi))
    return out


def embedded(rects):
    """Whether rectangles on a grid form a surface that nowhere touches itself, by counting unit squares
    around every grid edge and grid point. Shares no idea with the engine's test."""
    squares = collections.Counter()
    for axis, lo, hi in rects:
        u, v = [k for k in range(3) if k != axis]
        for i in range(lo[u], hi[u]):
            for j in range(lo[v], hi[v]):
                p = [0, 0, 0]
                p[axis], p[u], p[v] = lo[axis], i, j
                squares[axis, tuple(p)] += 1
    if max(squares.values()) > 1:
        return False
    edges, points = collections.Counter(), collections.defaultdict(list)
    for axis, p in squares:
        u, v = [k for k in range(3) if k != axis]

        def step(q, k):
            return tuple(x + (i == k) for i, x in enumerate(q))

        for q, k in ((p, u), (p, v), (step(p, v), u), (step(p, u), v)):
            edges[q, k] += 1
        for q in (p, step(p, u), step(p, v), step(step(p, u), v)):
            # At this corner the square joins two of the six directions.
            points[q].append(((u, q[u] == p[u]), (v, q[v] == p[v])))
    if any(n != 2 for n in edges.values()):
        return False
    for links in points.values():  # the squares around a point must form one ring
        ring, left = {links[0][0]}, list(links)
        while True:
            near = [x for x in left if x[0] in ring or x[1] in ring]
            if not near:
                break
            for x in near:
                ring.update(x)
                left.remove(x)
        if left:
            return False
    return True


def test_self_intersection():
    """Random block shapes, compared with a separate way to tell whether a surface meets itself."""
    rng = random.Random(5)
    out = TMP / "blocks"
    c = Client(EXE, TMP / "blocks-project", out)
    sides = ["normal:+x", "normal:-x", "normal:+y", "normal:-y", "normal:+z", "normal:-z"]
    more = ["", " & wall", " & !wall", " & !max:x", " & !min:x", " & !max:z", " & !min:y", " & cap"]
    tally = collections.Counter()
    for i in range(400):
        ops = [box("s", size_m=[rng.randint(1, 3) for _ in range(3)])]
        r = c.run(*ops)
        for _ in range(rng.randint(3, 9)):
            op = {"op": "extrude", "target": "s", "faces": rng.choice(sides) + rng.choice(more), "distance_m": rng.choice([1, 1, 2, 3, 0.5])}
            failed, got = c.tool("run", ops=[op])
            if failed:
                assert got["error"]["code"] in ("nothing_selected", "check_failed", "bad_selector"), got
            else:
                ops.append(op)
                r = got
        ok = c.ok("check", target="s")["ok"]
        c.run({"op": "export_glb", "file": "s.glb", "overwrite": True})
        faces = rectangles(out / "s.glb")
        if faces is None:
            tally["not on the grid"] += 1
        else:
            assert ok == embedded(faces) and (ok or r["self_intersection"] == "found"), (ops, ok, r)
            tally["sound" if ok else "meets itself"] += 1
        c.run({"op": "delete", "target": "s"})
    assert tally["sound"] > 100 and tally["meets itself"] > 50, tally
    assert c.close() == 0
    return str(dict(tally))


def test_honest_replies():
    c = Client(EXE, TMP / "honest")
    empty = c.ok("check")
    assert not empty["ok"] and "nothing to check" in json.dumps(empty["problems"])
    r = c.run(box("u", size_m=[4, 2, 1]), {"op": "extrude", "target": "u", "faces": "top", "distance_m": 1})
    assert r["self_intersection"] == "none" and not r.get("warnings") and "self_intersection" not in c.run({"op": "transform", "target": "u", "location_m": [1, 0, 0]})
    # Sheets with no thickness.
    c.run(box("in"))
    r = c.run({"op": "add_cylinder", "name": "p", "sides": 6}, {"op": "extrude", "target": "p", "faces": "top | bottom | normal:+x", "distance_m": 1})
    assert r["self_intersection"] == "found" and "passes through itself" in json.dumps(r["warnings"]), r
    ok = c.ok("check", target="p")
    assert not ok["ok"] and "passes through itself" in json.dumps(ok["problems"])
    assert c.ok("query", what="object", target="p")["mesh_before_transform"]["self_intersecting_pairs"] > 0
    c.run({"op": "delete", "target": "p"})
    # Too much to look at within a run: it says so, and check does look.
    r = c.run({"op": "add_uv_sphere", "name": "big", "segments": 400, "rings": 300})
    assert r["self_intersection"] == "not_checked" and "check tool" in json.dumps(r["warnings"]), r
    assert c.ok("check", target="big")["ok"]
    c.run({"op": "delete", "target": "big"})

    # Positions under a parent, and who else moved.
    r = c.run(box("child", parent="u", location_m=[0, 0, 5]))
    assert "count from the parent" in r["warnings"][0]
    assert r["created"][0]["parent"] == "u" and r["created"][0]["origin_in_scene_m"] == [1, 0, 5]
    r = c.run({"op": "transform", "target": "u", "location_m": [2, 0, 0]})
    assert r["moved_with_parent"] == ["child"] and not r.get("warnings")
    rev = r["revision"]
    e = c.bad("missing_param", "history", action="undo")
    assert f"revision {rev}" in e["hint"] and f"{rev - 1}" in e["hint"], e
    assert c.ok("history", action="undo", revision=rev - 1)["moved_with_parent"] == ["child"]
    c.bad("revision_conflict", "history", action="undo", revision=1, if_revision=1)
    assert c.ok("query")["revision"] == rev + 1

    # Pages of a list join up without a gap.
    seen, at = [], 0
    while at is not None:
        page = c.ok("query", what="list", limit=1, offset=at)
        seen += [o["name"] for o in page["objects"]]
        at = page.get("next_offset")
    assert seen == ["u", "in", "child"] or sorted(seen) == ["child", "in", "u"], seen

    # A file rounds to 32 bits; the reply gives the largest error and warns when it matters.
    r = c.run({"op": "export_glb", "file": "near.glb", "overwrite": True})
    assert r["file"]["largest_rounding_m"] < 1e-6 and not r.get("warnings"), r
    r = c.run(box("wide", size_m=[80000.03, 1, 1]), {"op": "export_glb", "file": "far.glb"})
    assert r["file"]["largest_rounding_m"] > 1e-4 and "32-bit" in json.dumps(r["warnings"]), r

    # Thinner than anything can measure, by scale on scale.
    e = c.bad("out_of_range", "run", ops=[box("t1", scale=[1, 1, 1e-4]), box("t2", parent="t1", scale=[1, 1, 1e-4])])
    assert "thick" in e["message"], e
    # Names that look the same must be the same; other scripts and joined emoji are fine.
    for name in ["a\u200bb", "a\u00a0b", "\u202eab", "a\u200d", "\ufeffa", "a\u2028b", "a\u00adb"]:
        c.bad("bad_name", "run", ops=[box(name)])
    c.run(box("柱" * 63), box("\U0001F469\u200d\U0001F680"), dry_run=True)
    c.bad("bad_name", "run", ops=[box("柱" * 64)])
    assert c.close() == 0
    return "empty scene, self-intersection, parents, rounding, thin objects and names"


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
