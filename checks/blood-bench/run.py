"""Alternate the Blood and C benchmarks and compare them. Usage: python run.py [rounds]

cycles = CPU reference cycles used by all threads of the process (steady under load);
wall   = elapsed time (only meaningful when other programs leave the cores alone).
"""
import collections, ctypes, os, statistics as st, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
PROGS = {"blood": [os.path.join(HERE, "blood", "bb.exe")], "c": [os.path.join(HERE, "c", "bench.exe")]}
NUMPY = [sys.executable, os.path.join(HERE, "numpy", "bench.py")]
MHZ = 3600.0  # i7-9700K reference clock, for turning cycles into milliseconds

class FT(ctypes.Structure): _fields_ = [("lo", ctypes.c_uint32), ("hi", ctypes.c_uint32)]
def sys_times():
    f = FT(), FT(), FT(); ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, f))
    idle, kern, user = ((x.hi << 32) | x.lo for x in f); return idle, kern + user
def busy(seconds=0.4):
    """Share of all cores in use by everything else."""
    i0, t0 = sys_times(); time.sleep(seconds); i1, t1 = sys_times(); return 1 - (i1 - i0) / max(1, t1 - t0)

rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 6
wall, cyc, hashes, loads = (collections.defaultdict(list) for _ in range(4)); hashes = collections.defaultdict(set)
def run(name, cmd):
    before = busy(); out = subprocess.run(cmd, capture_output=True, text=True); after = busy()
    if out.returncode: sys.exit(f"{name} failed: {out.stderr[-400:]}")
    loads[name] += [before, after]
    for line in out.stderr.splitlines():
        k, us, mc, h = line.split()
        if h != "0": hashes[k].add(h)
        if us != "0": wall[k, name].append(int(us) / 1000); cyc[k, name].append(int(mc) * 1000 / MHZ)
for _ in range(rounds):
    for name, cmd in PROGS.items(): run(name, cmd)
run("numpy", NUMPY)

print("load from other programs, before/after each run:")
for n, v in loads.items(): print(f"  {n:6} median {st.median(v):4.0%}  max {max(v):4.0%}")
quiet = st.median([x for v in loads.values() for x in v]) < 0.15
print("machine was", "quiet" if quiet else "BUSY: wall times and *_par rows are provisional")
print(f"\n{'kernel':14}{'who':7}{'n':>3}{'cpu min':>9}{'cpu med':>9}{'wall min':>10}{'wall med':>10}   (ms)")
for k in dict.fromkeys(k for k, _ in wall):
    for n in ("blood", "c", "numpy"):
        if (k, n) in wall:
            w, c = wall[k, n], cyc[k, n]; show = lambda f, v: f"{f(v):9.1f}" if any(v) else f"{'-':>9}"
            print(f"{k:14}{n:7}{len(w):3}{show(min, c)}{show(st.median, c)} {min(w):9.1f} {st.median(w):9.1f}")
    if (k, "blood") in wall and (k, "c") in wall:
        r = lambda f, t: f(t[k, "blood"]) / f(t[k, "c"])
        print(f"{'':14}{'ratio':7}{'':3}{r(min, cyc):8.2f}x{r(st.median, cyc):8.2f}x {r(min, wall):8.2f}x {r(st.median, wall):8.2f}x")
bad = [k for k, h in hashes.items() if len(h) != 1]
print("\nresults:", "MISMATCH in " + ", ".join(bad) if bad else "Blood and C hashes identical for every kernel")
