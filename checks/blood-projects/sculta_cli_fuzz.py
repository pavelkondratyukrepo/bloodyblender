"""Random boolean pairs through a Sculta command line, judged by volume arithmetic. Works for both Sculta and sculta-blood.

python sculta_cli_fuzz.py EXE PAIRS SEED [OUT.json]
Checks: union + intersection = a + b, a-b + intersection = a, b-a + intersection = b (relative error 1e-4).
"""
import collections, json, random, subprocess, sys

EXE, PAIRS, SEED = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
R = random.Random(SEED)
L = "extrude2d([(0,0),(2,0),(2,0.5),(0.5,0.5),(0.5,1.5),(0,1.5)],0,1)"
OPS = {"u": "a|add(b)", "i": "a|intersect(b)", "d": "a|cut(b)", "e": "b|cut(a)"}


def shape(snap):
    def q(a, b):
        v = R.uniform(a, b)
        return round(v * 4) / 4 if snap else round(v, 4)
    d = lambda: max(0.25, q(0.3, 2.5))
    s = R.choice([f"box({d()},{d()},{d()})", f"cyl({d()},{d()},segs={R.choice([6, 16, 32])})", f"sphere({d()},segs=16,rings=8)",
                  f"cone({d()},{max(.25, q(.2, 1))},{d()},segs=16)", "torus(1.25,0.5,segs=24,rings=12)", L])
    rot = R.choice(["", "|rot(0,0,90)", "|rot(90,0,0)", "|rot(0,0,45)"]) if snap else \
        "|rot(%.3f,%.3f,%.3f)" % tuple(R.uniform(0, 360) for _ in range(3))
    return f"{s}{rot}|move({q(-1, 1)},{q(-1, 1)},{q(-1, 1)})"


def volumes(code):
    p = subprocess.run([EXE, "eval", "--json", "-"], input=code.encode(), capture_output=True, timeout=60)
    text = p.stdout.decode(errors="replace")
    try:
        j = json.loads(text)
        if j.get("ok"):
            return {k: v["volume"] for k, v in j["parts"].items()}, ""
        return None, str(j.get("error"))
    except ValueError:
        return None, f"exit {p.returncode}: " + (p.stderr.decode(errors="replace") or text)[-200:]


n, bad, refused = collections.Counter(), [], []
for index in range(PAIRS):
    snap = R.random() < 0.6
    a, b = shape(snap), shape(snap)
    head = f"a={a}\nb={b}\n"
    v, why = volumes(head + "\n".join(f"{k}={o}" for k, o in OPS.items()))
    n["pairs"] += 1
    if v is None:  # one refusal fails the script, so find out which operations refuse
        v, why = volumes(head)
        if v is None:
            n["input refused"] += 1
            refused.append([index, "input", a, b, why])
            continue
        for k, o in OPS.items():
            w, why = volumes(head + f"{k}={o}")
            if w:
                v[k] = w[k]
            else:
                n["operations refused"] += 1
                refused.append([index, o, a, b, why])
    # A missing term is allowed only as an empty intersection; the other checks then need v[i] = 0.
    if not all(k in v for k in "ude"):
        n["not checkable"] += 1
        continue
    i = v.get("i", 0.0)
    total = v["a"] + v["b"]
    err = max(abs(v["u"] + i - total), abs(v["d"] + i - v["a"]), abs(v["e"] + i - v["b"])) / total
    if "i" not in v and err > 1e-4:
        n["intersection refused, not empty"] += 1
    elif err > 1e-4:
        n["wrong"] += 1
        bad.append([err, index, a, b, v])
    else:
        n["ok"] += 1
print(dict(n))
print("WRONG", *sorted(bad, reverse=True)[:5], sep="\n")
print("REASONS", collections.Counter(r[4][:60] for r in refused).most_common(6))
if len(sys.argv) > 4:
    with open(sys.argv[4], "w", encoding="utf-8", newline="\n") as f:
        json.dump({"counts": n, "wrong": bad, "refused": refused}, f, indent=1)
