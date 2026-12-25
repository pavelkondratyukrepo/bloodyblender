"""Run a build with limits: optional CPU cores, wait for free memory, stop if it runs out.

python guard.py [--need GB] [--floor GB] [--wait MIN] -- command args...

Windows only. The command and all its children run in one job object, so stopping it stops only what
this script started. Prints time, peak memory of the whole job and lowest free memory at the end.
Part of BloodyBlender's test of lassejlv/blood-blender (commit 536c3f4, GPL-3.0); this file is our own, GPL-3.0-or-later.
"""
import argparse, ctypes as C, subprocess, sys, time
from ctypes import wintypes as W

k = C.WinDLL("kernel32", use_last_error=True)
k.CreateJobObjectW.restype = W.HANDLE
k.OpenProcess.restype = W.HANDLE
for f in (k.AssignProcessToJobObject, k.SetInformationJobObject, k.QueryInformationJobObject, k.TerminateJobObject):
    f.restype = W.BOOL
k.AssignProcessToJobObject.argtypes = [W.HANDLE, W.HANDLE]
k.SetInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD]
k.QueryInformationJobObject.argtypes = [W.HANDLE, C.c_int, C.c_void_p, W.DWORD, C.c_void_p]
k.TerminateJobObject.argtypes = [W.HANDLE, W.UINT]


class Mem(C.Structure):
    _fields_ = [("len", W.DWORD), ("load", W.DWORD)] + [(n, C.c_uint64) for n in "tp ap tpf apf tv av aev".split()]


class Basic(C.Structure):
    _fields_ = [("a", C.c_int64), ("b", C.c_int64), ("flags", W.DWORD), ("minws", C.c_size_t), ("maxws", C.c_size_t),
                ("active", W.DWORD), ("affinity", C.c_size_t), ("priority", W.DWORD), ("sched", W.DWORD)]


class Extended(C.Structure):
    _fields_ = [("basic", Basic), ("io", C.c_uint64 * 6), ("pml", C.c_size_t), ("jml", C.c_size_t),
                ("peak_process", C.c_size_t), ("peak_job", C.c_size_t)]


def free():
    m = Mem(len=C.sizeof(Mem))
    k.GlobalMemoryStatusEx(C.byref(m))
    return m.ap / 2**30, m.apf / 2**30


ap = argparse.ArgumentParser()
ap.add_argument("--need", type=float, default=8)
ap.add_argument("--floor", type=float, default=3)
ap.add_argument("--wait", type=float, default=20, help="minutes to wait for free memory")
ap.add_argument("--cores", type=lambda s: int(s, 0), default=0, help="affinity mask, such as 0x70; also set BLOOD_JOBS and BLOOD_THREADS")
ap.add_argument("cmd", nargs="+")
a = ap.parse_args()

end = time.time() + a.wait * 60
while free()[0] < a.need or free()[1] < min(a.need, 5):  # leave room to commit too
    if time.time() > end:
        sys.exit(f"guard: only {free()[0]:.1f} GB free after waiting {a.wait} min")
    time.sleep(10)
print(f"guard: start with {free()[0]:.1f} GB free, {free()[1]:.1f} GB left to commit", flush=True)
job = k.CreateJobObjectW(None, None)
info = Extended()
info.basic.flags = 0x2000 | (0x10 if a.cores else 0)  # kill on close, affinity
info.basic.affinity = a.cores
if not k.SetInformationJobObject(job, 9, C.byref(info), C.sizeof(info)):
    sys.exit(f"guard: job settings failed, error {C.get_last_error()}")
t = time.time()
p = subprocess.Popen(a.cmd, creationflags=0x4)  # suspended until it is in the job
if not k.AssignProcessToJobObject(job, int(p._handle)):
    p.kill()
    sys.exit("guard: could not put the command in a job")
C.WinDLL("ntdll").NtResumeProcess(W.HANDLE(int(p._handle)))
low, low_commit, stopped = 1e9, 1e9, False
while p.poll() is None:
    f, c = free()
    low, low_commit = min(low, f), min(low_commit, c)
    if f < a.floor:
        stopped = True
        k.TerminateJobObject(job, 99)
        break
    time.sleep(0.2)
code = p.wait()
k.QueryInformationJobObject(job, 9, C.byref(info), C.sizeof(info), None)
print(f"guard: {'STOPPED, memory below the floor' if stopped else f'exit {code}'}; {time.time() - t:.0f} s; "
      f"peak {info.peak_job / 2**30:.2f} GB for the job, {info.peak_process / 2**30:.2f} GB for one process; "
      f"lowest free {low:.1f} GB, lowest commit left {low_commit:.1f} GB", flush=True)
sys.exit(code)
