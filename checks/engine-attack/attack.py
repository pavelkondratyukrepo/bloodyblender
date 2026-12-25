"""Reproduces the faults in docs/reports/10-engine-attack.md against a built engine. Windows only.

    python checks/engine-attack/attack.py path/to/bloody.exe [fault number ...]

Each fault is tried twice in fresh temporary projects. Prints REPRODUCED or gone, and exits with
the number of faults that still reproduce. Uses only the engine's own MCP interface, plus Python
playing the part of another program that locks, cuts or links a file.
"""
import msvcrt
import os
import pathlib
import shutil
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "engine" / "tests"))
sys.dont_write_bytecode = True
from client import Client  # noqa: E402

EXE = sys.argv[1]
TMP = pathlib.Path(tempfile.mkdtemp(prefix="engine-attack-"))
count = 0


def project():
    global count
    count += 1
    p = TMP / str(count)
    p.mkdir()
    return p


def box(name, **more):
    return dict(op="add_box", name=name, **more)


def extrude(target, faces, distance, **more):
    return dict(op="extrude", target=target, faces=faces, distance_m=distance, **more)


def export(file, **more):
    return dict(op="export_glb", file=file, **more)


def volume(c, name):
    return c.ok("query", what="object", target=name)["in_scene"]["volume_m3"]


def fault_1():
    """A run that adds and deletes an object, then one more run: the project can never be opened again."""
    p = project()
    c = Client(EXE, p)
    first = c.run(box("tmp"), dict(op="delete", target="tmp"))["status"]
    saved = c.run(box("real"))["status"]
    c.close()
    c = Client(EXE, p)
    failed, r = c.tool("query")
    c.p.kill()
    return failed, f"runs said {first}, {saved}; reopening said: {r['error']['message'] if failed else 'ok'}"


def fault_2():
    """A saved run is answered with an error when the engine crashes while a second server waits."""
    for _ in range(10):  # it is a race, won about 2 times in 3
        p = project()
        a = Client(EXE, p, crash="after_journal:2")  # the engine's own switch: crash just after saving run 2
        a.run(box("a"))
        b = Client(EXE, p)
        waiting = threading.Thread(target=b.tool, args=("query",))  # refused, then tries again
        waiting.start()
        time.sleep(0.5)
        failed, r = a.tool("run", ops=[extrude("a", "top", 1)])
        waiting.join()
        if not failed:
            a.close()
            b.close()
            continue
        b.tool("query")
        before = volume(b, "a")
        b.close()
        a.tool("query")
        a.run(extrude("a", "top", 1))  # what an agent does after an error
        after = volume(a, "a")
        a.close()
        return before == 12, f"reply: {r['error']['message']!r}; volume was already {before}, and {after} after trying again"
    return False, "the restarted engine always got the project back"


def fault_3():
    """Extruding one arm of a U through the other is accepted as a sound solid, with a wrong volume."""
    c = Client(EXE, project())
    c.run(box("u"), extrude("u", "right", 1), extrude("u", "left", 1), extrude("u", "wall & normal:+z", 2))
    r = c.run(extrude("u", "wall & normal:-x & !min:x", 4))
    ok = c.ok("check", target="u")["ok"]
    v = volume(c, "u")
    # One extrude on a fresh prism is enough for a sheet with no thickness.
    r2 = c.run(dict(op="add_cylinder", name="h", sides=6), extrude("h", "top | bottom | normal:+x", 1))
    c.close()
    return v == 40 and ok, f"volume {v} (really 36), check ok={ok}, warnings {r['warnings']}; prism with loose sheets: {r2['status']}, warnings {r2['warnings']}"


def fault_4():
    """A run that fails because the journal cannot be written has already replaced the exported file."""
    p = project()
    c = Client(EXE, p, p / "out")
    c.run(box("a"), export("x.glb"))
    old = (p / "out" / "x.glb").read_bytes()
    fd = os.open(p / "journal.log", os.O_RDWR | os.O_BINARY)
    os.lseek(fd, os.path.getsize(p / "journal.log"), 0)
    msvcrt.locking(fd, msvcrt.LK_NBLCK, 100000)  # stands in for a full disk
    failed, r = c.tool("run", ops=[box("b"), export("x.glb", overwrite=True)])
    os.close(fd)
    changed = (p / "out" / "x.glb").read_bytes() != old
    c.close()
    return failed and changed, f"{r['error']['message'] if failed else 'saved'!r}; the old file was replaced: {changed}"


def fault_5():
    """A journal that lost its last byte loses a confirmed run, and nothing says so."""
    p = project()
    c = Client(EXE, p)
    for i in range(3):
        c.run(box(f"b{i}"))
    c.close()
    log = p / "journal.log"
    log.write_bytes(log.read_bytes()[:-1])
    c = Client(EXE, p)
    q = c.ok("query")
    c.close()
    told = "notice" in q or any("drop" in x or "lost" in x for x in c.log)
    return q["objects"] == 2 and not told, f"3 runs confirmed, {q['objects']} left, agent told: {told}"


def fault_6():
    """Exporting x.glb destroys a file named x.glb.part, and writes through it if it is a hard link."""
    p = project()
    out = p / "out"
    c = Client(EXE, p, out)
    c.run(box("a"))
    (out / "x.glb.part").write_text("mine")
    c.run(export("x.glb"))
    outside = p / "outside.txt"
    outside.write_text("mine")
    os.link(outside, out / "y.glb.part")
    c.run(export("y.glb"))
    c.close()
    gone, wrote = not (out / "x.glb.part").exists(), outside.read_bytes()[:4] == b"glTF"
    return gone and wrote, f"x.glb.part gone: {gone}; file outside the folder overwritten: {wrote}"


def fault_7():
    """The lock file can be deleted while in use; then two engines share a project and one loses its work."""
    p = project()
    a = Client(EXE, p)
    a.run(box("a"))
    try:
        (p / "lock").unlink()
    except OSError as e:
        a.close()
        return False, str(e)
    b = Client(EXE, p)
    said = [b.tool("run", ops=[box("from_b")])[1].get("status"), a.tool("run", ops=[box("from_a")])[1].get("status")]
    a.close()
    b.close()
    c = Client(EXE, p)
    names = c.ok("query")["names"]
    c.close()
    return said == ["committed"] * 2 and len(names) == 2, f"both said {said}; left in the project: {names}"


def fault_8():
    """Small scales multiply down a chain of parents until objects have no size; volume becomes null."""
    c = Client(EXE, project())
    ops = [box(f"c{i}", scale=[1e-4] * 3, **({"parent": f"c{i - 1}"} if i else {})) for i in range(25)]
    r = c.run(*ops)
    q = c.ok("query", what="object", target="c24")["in_scene"]
    ok = c.ok("check")["ok"]
    c.close()
    return q["volume_m3"] is None and ok, f"{r['status']}, warnings {r['warnings']}, check ok={ok}, volume {q['volume_m3']}"


def fault_9():
    """max:z also takes faces 0.1 mm lower when the object is 100 km tall."""
    c = Client(EXE, project())
    c.run(box("t", size_m=[1, 1, 100000]), extrude("t", "right", 1), extrude("t", "top", 0.0001), extrude("t", "max:z", 1, tag="sel"))
    n = c.ok("query", what="object", target="t")["face_tags"]["sel"]
    c.close()
    return n > 1, f"{n} faces taken, 1 is highest"


def fault_10():
    """'Did you mean' only looks at the first 2,000 names."""
    c = Client(EXE, project())
    c.run(box("a"), dict(op="radial_array", target="a", count=3000), box("chimney"))
    e = c.bad("not_found", "query", what="object", target="chimny")
    c.close()
    return "chimney" not in e.get("hint", ""), f"asked for 'chimny', hint: {e.get('hint')!r}"


faults = {int(n[6:]): f for n, f in list(globals().items()) if n.startswith("fault_")}
wanted = [int(x) for x in sys.argv[2:]] or sorted(faults)
left = 0
for n in wanted:
    results = [faults[n]() for _ in range(2)]
    hits = sum(bool(r[0]) for r in results)
    left += hits > 0
    print(f"{n:2}  {'REPRODUCED' if hits else 'gone'} {hits}/2  {faults[n].__doc__}\n      {results[-1][1]}", flush=True)
shutil.rmtree(TMP, ignore_errors=True)
print(f"{left} of {len(wanted)} faults reproduce")
sys.exit(left)
