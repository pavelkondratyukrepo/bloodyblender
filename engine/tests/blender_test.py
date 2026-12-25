"""Compares exported .glb files with the same shapes made by Blender's own tools.

    python tests/blender_test.py path/to/bloody.exe path/to/blender.exe
"""
import json
import pathlib
import subprocess
import sys
import tempfile

from client import Client

EXE, BLENDER = sys.argv[1:3]
HERE = pathlib.Path(__file__).resolve().parent
TMP = pathlib.Path(tempfile.mkdtemp(prefix="bloody-blender-"))

OPS = [
    dict(op="add_box", name="box", size_m=[1, 2, 3], location_m=[1, 2, 3], rotation_deg=[10, 20, 30]),
    dict(op="add_box", name="mirrored", size_m=[1, 2, 3], location_m=[6, 0, 0], rotation_deg=[0, 0, 25], scale=[-1, 1, 2]),
    dict(op="add_cylinder", name="drum", radius_m=2, height_m=1, sides=64, location_m=[0, 8, 0]),
    dict(op="add_cylinder", name="five", sides=5, location_m=[5, 8, 0]),
    dict(op="add_cylinder", name="seven", radius_m=1.5, height_m=0.5, sides=7, location_m=[9, 8, 0], rotation_deg=[90, 0, 15], scale=[1, 2, 3]),
    dict(op="add_cylinder", name="three", height_m=1, sides=3, location_m=[13, 8, 0]),
    dict(op="add_uv_sphere", name="ball", location_m=[0, 14, 0]),
    dict(op="add_uv_sphere", name="odd ball", radius_m=0.7, segments=7, rings=5, location_m=[4, 14, 0], rotation_deg=[33, -120, 270], scale=[1, 2, 0.5]),
    dict(op="add_uv_sphere", name="small ball", radius_m=0.01, segments=3, rings=3, location_m=[8, 14, 0]),
    dict(op="add_box", name="arm", location_m=[0, 20, 0], rotation_deg=[0, 30, 45], scale=[2, 1, 0.5]),
    dict(op="add_cylinder", name="hand", radius_m=0.5, height_m=1, sides=12, location_m=[0, 0, 3], rotation_deg=[45, 0, 0], parent="arm"),
    dict(op="add_uv_sphere", name="finger", radius_m=0.3, segments=8, rings=6, location_m=[1, 1, 1], scale=[-1, 1, 1], parent="hand"),
    dict(op="add_box", name="tower", location_m=[10, 20, 0]),
    dict(op="extrude", target="tower", faces="top", distance_m=1.5),
    dict(op="extrude", target="tower", faces="wall & normal:+x", distance_m=0.75),
    dict(op="add_box", name="corner", location_m=[16, 20, 0]),
    dict(op="extrude", target="corner", faces="top | right", distance_m=0.5),
    dict(op="add_cylinder", name="cap", height_m=1, sides=9, location_m=[22, 20, 0]),
    dict(op="extrude", target="cap", faces="max:z", distance_m=2),
    dict(op="add_box", name="post", size_m=[0.2, 0.4, 2], location_m=[4, 30, 0], rotation_deg=[0, 0, 10]),
    dict(op="radial_array", target="post", count=5, center_m=[0, 30, 0]),
    dict(op="add_cylinder", name="spoke", radius_m=0.1, height_m=1, sides=6, location_m=[20, 30, 3], scale=[1, 1, 2]),
    dict(op="radial_array", target="spoke", count=3, axis="x", angle_deg=90, center_m=[20, 30, 0]),
    dict(op="export_glb", file="actual.glb"),
]


def blender(script, *args):
    cmd = [BLENDER, "--background", "--factory-startup", "-t", "2", "--python-exit-code", "1", "--python", str(script), "--", *map(str, args)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    return r.returncode, r.stdout + r.stderr


c = Client(EXE, TMP / "project", TMP)
made = c.run(*OPS)
objects = c.ok("query")["objects"]
volumes = {o["name"]: c.ok("query", what="object", target=o["name"])["in_scene"]["volume_m3"] for o in c.ok("query", what="list")["objects"]}
assert c.ok("check")["ok"]
assert c.close() == 0

code, text = blender(HERE / "blender_scene.py", TMP / "expected.glb")
if code or not (TMP / "expected.glb").exists():
    sys.exit("FAIL  Blender could not build the expected scene\n" + text[-3000:])
report = TMP / "report.json"
code, text = blender(HERE.parents[1] / "checks" / "compare" / "compare_glb.py", TMP / "expected.glb", TMP / "actual.glb", "--topology", "--json", report)
if code:
    sys.exit(f"FAIL  the files differ ({TMP})\n" + text[-6000:])
data = json.loads(report.read_text(encoding="utf-8"))
print(f"pass  blender: {objects} objects match on counts, bounds, area, volume, edges and surface distance")
if "-v" in sys.argv:
    print(json.dumps(data)[:3000], volumes)
