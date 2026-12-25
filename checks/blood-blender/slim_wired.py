"""Cut pkg/wired of blood-blender down to some packages, so that the program builds in less memory.

python slim_wired.py FULL_WIRED_FOLDER REPO PACKAGE...

FULL_WIRED_FOLDER is a copy of pkg/wired as tools/wire writes it. Operators of the packages left out are
missing from the program, and it says so when they are called.
Our own code for testing lassejlv/blood-blender (commit 536c3f4, GPL-3.0). GPL-3.0-or-later.
"""
import os, re, sys

full, repo, keep = sys.argv[1], sys.argv[2], sys.argv[3:]
kept = total = 0
out = []
for line in open(os.path.join(full, "wired.blood"), encoding="utf-8"):
    m = re.match(r"    r\.[a-z_.]+\(([\w.]+)\.\w+\.\w+\(\)\)", line)
    if m:
        total += 1
        space = m.group(1)
        if not any(space == k or space.startswith(k + ".") for k in keep):
            continue
        kept += 1
    out.append(line)
open(os.path.join(repo, "pkg/wired/wired.blood"), "w", encoding="utf-8", newline="\n").writelines(out)
deps = [l for l in open(os.path.join(full, "package.blood"), encoding="utf-8") if "Dep {" not in l or re.search(r'name: "([^"]+)"', l).group(1) in keep + ["ops"]]
open(os.path.join(repo, "pkg/wired/package.blood"), "w", encoding="utf-8", newline="\n").writelines(deps)
print(f"kept {kept} of {total} registrations (counting both lists)")
