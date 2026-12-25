"""Judge blood-earcut and bloodvh from outside: exact fractions for areas, brute force in 64-bit for rays and closest points.

python geom_check.py GEOM_PROBE_EXE WORK_DIR
Build the probe in a workspace that holds geom_probe, bloodvh and blood-earcut side by side.
"""
import math, random, struct, subprocess, sys
from fractions import Fraction as F
import numpy as np

EXE, OUT = sys.argv[1:3]
f32 = lambda v: struct.unpack("<f", struct.pack("<f", v))[0]


def probe(mode, words):
    a, b = f"{OUT}/{mode}.in", f"{OUT}/{mode}.out"
    with open(a, "wb") as f:
        f.write(b"".join(struct.pack("<d", w) if isinstance(w, float) else struct.pack("<Q", w) for w in words))
    subprocess.run([EXE, mode, a, b], check=True, timeout=100)
    return open(b, "rb").read()


# ---- polygons: outline first, then holes; every one is valid (rings may touch at points)
def ngon(n, r, x=0.0, y=0.0, back=False):
    p = [(x + r * math.cos(2 * math.pi * i / n), y + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return p[::-1] if back else p


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


rnd = random.Random(1)
wob = [(1 + rnd.random()) for _ in range(500)]
spiral = [(r * math.cos(t), r * math.sin(t)) for t, r in ((i * .1, 1 + i * .02) for i in range(200))]
spiral += [((r + .1) * math.cos(t), (r + .1) * math.sin(t)) for t, r in ((i * .1, 1 + i * .02) for i in reversed(range(200)))]
POLY = {
    "square with extra points on its sides": [[(0, 0), (1, 0), (2, 0), (4, 0), (4, 1), (4, 4), (3, 4), (0, 4), (0, 3)]],
    "comb with 40 teeth": [[(0, -1)] + [(80, -1)] + [p for i in reversed(range(40)) for p in ((2 * i + 1.5, 0), (2 * i + 1, 9), (2 * i + .5, 0))]],
    "square, one hole": [rect(0, 0, 4, 4), rect(1, 1, 2, 2)],
    "hole corner touches a side": [rect(0, 0, 4, 4), [(0, 2), (1, 1), (2, 2), (1, 3)]],
    "hole corner touches an outline corner": [rect(0, 0, 4, 4), [(0, 0), (2, 1), (1, 2)]],
    "two holes touch at a corner": [rect(0, 0, 6, 6), rect(1, 1, 3, 3), rect(3, 3, 5, 5)],
    "holes in line with each other and the outline": [rect(0, 0, 9, 3), rect(1, 1, 2, 2), rect(3, 1, 4, 2), rect(5, 1, 6, 2), rect(7, 1, 8, 2)],
    "hole with extra points on its sides": [rect(0, 0, 4, 4), [(1, 1), (1, 2), (1, 3), (2, 3), (3, 3), (3, 1), (2, 1)]],
    "100 holes": [rect(0, 0, 20, 20)] + [rect(2 * i + .5, 2 * j + .5, 2 * i + 1.5, 2 * j + 1.5) for i in range(10) for j in range(10)],
    "sliver 1e-9 high": [[(0, 0), (1, 0), (2, 1e-9), (0.5, 1e-9)]],
    "sliver with a sliver hole": [rect(0, 0, 1, 1e-6), [(.2, 2e-7), (.8, 3e-7), (.5, 8e-7)]],
    "nearly straight side, 1e-12 off": [[(0, 0), (1, 1e-12), (2, -1e-12), (3, 1e-12), (4, 0), (4, 1), (0, 1)]],
    "ring 1e-6 wide, 64 sides": [ngon(64, 1.0), ngon(64, 1.0 - 1e-6)],
    "both rings the wrong way round": [ngon(12, 3.0, back=True), ngon(7, 1.0)],
    "spiral, 400 points": [spiral],
    "random star shape, 500 points": [[(wob[i] * math.cos(i * math.pi / 250), wob[i] * math.sin(i * math.pi / 250)) for i in range(500)]],
    "repeated points": [[(0, 0), (0, 0), (2, 0), (2, 0), (2, 2), (0, 2), (0, 2)]],
    "keyhole: one ring that touches itself along a cut": [[(0, 0), (4, 0), (4, 4), (0, 4), (0, 0), (1, 1), (1, 3), (3, 3), (3, 1), (1, 1)]],
    "millimetre detail 5 km from zero": [[(5000 + x * 1e-3, 5000 + y * 1e-3) for x, y in r] for r in (ngon(24, 5.0), ngon(9, 2.0, .3, .2))],
    "1e6 long, 1e-6 high, with a hole": [rect(0, 0, 1e6, 1e-6), rect(1e5, 2e-7, 9e5, 7e-7)],
}


def twice_area(ring):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))


def side(a, b, p):
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def overlap(s, t):  # interiors of two counterclockwise triangles
    return not any(all(side(u[i], u[(i + 1) % 3], p) <= 0 for p in v) for u, v in ((s, t), (t, s)) for i in range(3))


def check_cut():
    words = [len(POLY)]
    for rings in POLY.values():
        flat = [p for r in rings for p in r]
        starts, at = [], len(rings[0])
        for r in rings[1:]:
            starts.append(at)
            at += len(r)
        words += [len(flat), len(starts), *starts, *(float(c) for p in flat for c in p)]
    data = struct.unpack(f"<{len(raw := probe('cut', words)) // 8}Q", raw)
    at, fails = 0, {}
    for name, rings in POLY.items():
        for way in ("f64", "f32", "conforming", "refine"):
            n = data[at]
            idx = data[at + 1:at + 1 + n]
            at += 1 + n
            conv = (lambda c: F(f32(float(c)))) if way == "f32" else (lambda c: F(float(c)))
            R = [[(conv(x), conv(y)) for x, y in r] for r in rings]
            pts = [p for r in R for p in r]
            want = abs(twice_area(R[0])) - sum(abs(twice_area(r)) for r in R[1:])
            tris = [tuple(pts[i] for i in idx[k:k + 3]) for k in range(0, n, 3)]
            areas = [side(*t) for t in tris]
            flat, back = sum(a == 0 for a in areas), sum(a < 0 for a in areas)
            real = [t for t, a in zip(tris, areas) if a > 0]
            box = [(min(p[0] for p in t), max(p[0] for p in t), min(p[1] for p in t), max(p[1] for p in t)) for t in real]
            over = sum(1 for i in range(len(real)) for j in range(i) if box[i][0] < box[j][1] and box[j][0] < box[i][1]
                       and box[i][2] < box[j][3] and box[j][2] < box[i][3] and overlap(real[i], real[j]))
            ok = sum(areas) == want and not back and not over
            unused = len(set(range(len(pts))) - set(idx))
            print(f"{'ok  ' if ok else 'FAIL'} {way:10} {name}: {len(tris)} triangles, {flat} flat, {back} backwards, {over} overlaps, "
                  f"{unused} points unused" + ("" if sum(areas) == want else f", area off by {float((sum(areas) - want) / want):.2g}"))
            fails[way] = fails.get(way, 0) + (not ok)
    print("CUT failures out of", len(POLY), fails)


# ---- meshes
def sphere(n, m, bump):
    P = [(0., 0., 1.)] + [(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)) for a in (math.pi * i / m for i in range(1, m))
                          for b in (2 * math.pi * j / n for j in range(n))] + [(0., 0., -1.)]
    P = np.array(P)
    P = P * (1 + bump * np.sin(9 * P[:, :1]) * np.sin(9 * P[:, 1:2]) * np.sin(9 * P[:, 2:]))
    T = [(0, 1 + j, 1 + (j + 1) % n) for j in range(n)]
    for i in range(m - 2):
        for j in range(n):
            a, b = 1 + i * n + j, 1 + i * n + (j + 1) % n
            T += [(a, a + n, b), (b, a + n, b + n)]
    e = len(P) - 1
    T += [(e, e - n + (j + 1) % n, e - n + j) for j in range(n)]
    return P, np.array(T)


def brute_ray(o, d, A, E1, E2):
    p = np.cross(d, E2)
    det = np.einsum("ij,ij->i", E1, p)
    with np.errstate(divide="ignore", invalid="ignore"):
        s = o - A
        u = np.einsum("ij,ij->i", s, p) / det
        q = np.cross(s, E1)
        v = q @ d / det
        t = np.einsum("ij,ij->i", E2, q) / det
    ok = (det != 0) & (u >= 0) & (v >= 0) & (u + v <= 1) & (t >= 0)
    # How close the ray passes to an edge, to tell real misses from rounding.
    edge = np.abs(np.minimum(np.minimum(u, v), 1 - u - v))
    return (float(t[ok].min()) if ok.any() else None), float(np.nanmin(np.where((t >= 0) & (det != 0), edge, np.inf)))


def brute_near(p, A, B, C):
    best = np.full(len(A), np.inf)
    for s, e in ((A, B), (B, C), (C, A)):
        d = e - s
        t = np.clip(np.einsum("ij,ij->i", p - s, d) / np.maximum(np.einsum("ij,ij->i", d, d), 1e-300), 0, 1)
        best = np.minimum(best, np.linalg.norm(s + t[:, None] * d - p, axis=1))
    n = np.cross(B - A, C - A)
    nn = np.einsum("ij,ij->i", n, n)
    inside = nn > 0
    for s, e in ((A, B), (B, C), (C, A)):
        inside &= np.einsum("ij,ij->i", np.cross(e - s, p - s), n) >= 0
    plane = np.where(inside, np.abs(np.einsum("ij,ij->i", p - A, n)) / np.sqrt(np.maximum(nn, 1e-300)), np.inf)
    return float(np.minimum(best, plane).min())


def check_trace():
    g = np.random.default_rng(1)
    soup = g.uniform(-1, 1, (4000, 1, 3)) + g.normal(0, .05, (4000, 3, 3))
    thin = g.uniform(-1, 1, (4000, 1, 3)) + np.concatenate([np.zeros((4000, 1, 3)), g.normal(0, .5, (4000, 1, 3)), g.normal(0, 1e-4, (4000, 1, 3))], 1)
    ball = sphere(80, 40, .1)
    sets = {"bumpy sphere": ball, "random triangles": (soup.reshape(-1, 3), np.arange(12000).reshape(-1, 3)),
            "slivers": (thin.reshape(-1, 3), np.arange(12000).reshape(-1, 3)),
            "bumpy sphere, 10 km away": (ball[0] + 10000.0, ball[1])}
    N = 1500
    for name, (P, T) in sets.items():
        mid = P.mean(axis=0)
        O = mid + g.normal(0, 1.5, (N, 3))
        D = mid + g.uniform(-.8, .8, (N, 3)) - O
        Q = mid + g.uniform(-2, 2, (N, 3))
        words = [len(P), len(T), N, N, *map(float, P.ravel()), *map(int, T.ravel()),
                 *(float(x) for o, d in zip(O, D) for x in (*o, *d)), *map(float, Q.ravel())]
        raw = probe("trace", words)
        ids, vals = np.frombuffer(raw, "<u8")[::2], np.frombuffer(raw, "<f8")[1::2]
        for label, cast in (("against the same 32-bit input", lambda a: a.astype(np.float32).astype(np.float64)), ("against the 64-bit input", lambda a: a)):
            p, o, d, q = cast(P), cast(O), cast(D), cast(Q)
            A, B, C = p[T[:, 0]], p[T[:, 1]], p[T[:, 2]]
            wrong, worst, worst_edge, hits = 0, 0.0, 0.0, 0
            for i in range(N):
                t, edge = brute_ray(o[i], d[i], A, B - A, C - A)
                hit = ids[i] != 0xffffffff
                hits += t is not None
                err = abs(vals[i] - t) * np.linalg.norm(d[i]) if hit and t is not None else None
                if hit != (t is not None) or (err is not None and err > 1e-3):
                    wrong += 1
                    worst_edge = max(worst_edge, edge)
                elif err is not None:
                    worst = max(worst, err)
            near = [abs(vals[N + i] - brute_near(q[i], A, B, C)) for i in range(N)]
            print(f"TRACE {name}, {label}: {hits} of {N} rays hit; {wrong} different answers (farthest from an edge {worst_edge:.1e}); "
                  f"largest hit error {worst:.1e}; closest point: largest error {max(near):.1e}")


check_cut()
check_trace()
