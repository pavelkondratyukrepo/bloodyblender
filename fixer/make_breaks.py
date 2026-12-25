"""Make practice material for a Blood error fixer: break working code, keep what the compiler refuses.

The answer is always the original code, so no AI-written fix is used as a training target.
usage: python make_breaks.py PACKAGE_DIR OUT.jsonl [--seconds 50] [--seed 1] [--only src bench] [--license MIT] [--source NAME@COMMIT]
PACKAGE_DIR must be a scratch copy: files are changed and restored while this runs. `blood` must be on PATH.
"""
import argparse, collections, json, random, re, subprocess, time
from pathlib import Path

NAME = r"[a-z_][a-z0-9_]*"


def cut(m, _):
    return ""


def misspell(m, rng):
    w = m[0]
    if len(w) < 2: return w + "x"
    i = rng.randrange(len(w) - 1)
    return w[:i] + w[i + 1] + w[i] + w[i + 2:]


# Names an agent brings along from other languages. Only used where the Blood name on the left appears.
HABITS = {"len": ["length", "size", "count"], "push": ["append", "add", "push_back"], "clone": ["copy", "to_owned"],
          "contains": ["includes", "has"], "is_empty": ["empty", "isEmpty"], "sort": ["sorted"], "insert": ["set", "put"],
          "remove": ["delete", "erase"], "sqrt": ["square_root"], "abs": ["fabs"], "floor": ["round_down"], "map": ["collect"],
          "get": ["at"], "trim": ["strip"], "starts_with": ["startswith"], "ends_with": ["endswith"], "min": ["minimum"], "max": ["maximum"],
          "join": ["concat"], "split": ["tokenize"], "reverse": ["reversed"], "to_str": ["to_string", "toString"], "pop": ["pop_back"]}
MEMBERS = []    # every member name used in the package, filled in by main


def habit(m, rng):
    return rng.choice(HABITS[m[0]])


def other_member(m, rng):
    return rng.choice(MEMBERS)


def drop_argument(m, _):
    return m[0][:m[0].rindex(",")] + ")"


# name: (pattern to change, how). Each copies a mistake that is easy to make when new to Blood.
BREAKS = {
    "misspelled_name": (rf"(?<![\w.]){NAME}(?=[.(\[])", misspell),
    "misspelled_member": (rf"(?<=\.){NAME}(?=\()", misspell),
    "habit_method": (rf"(?<=\.)(?:{'|'.join(HABITS)})(?=\()", habit),
    "wrong_field": (rf"(?<=[a-z0-9_)\]]\.){NAME}(?![\w(.{{<])", other_member),
    "missing_argument": (r"\((?:[\w. ]+, )+[\w. ]+\)", drop_argument),
    "missing_match_arm": (r"(?<=\n)[ \t]+\.[A-Z]\w*(?:\([\w, ]*\))? => [^{}\n]*,\n", cut),
    "untyped_number": (r"(?<=\d)(?:[iu](?:8|16|32|64)|f32)\b", cut),
    "float_for_whole": (r"(?<=[ (])\d+(?=[,)])", lambda m, _: m[0] + ".0"),
    "missing_try": (r"(?<=\))\?(?!\?)", cut),
    "missing_mut_at_call": (r"(?<=[(,] )mut |(?<=\()mut ", cut),
    "missing_mut_parameter": (r"(?<=[(,])\s?mut (?=\w+:)", lambda m, _: " " if m[0][0] == " " else ""),
    "missing_clone": (r"\.clone\(\)", cut),
    "missing_move": (r"\bmove ", cut),
    "missing_needs": (r" needs \{[^}\n]*\}", cut),
    "missing_fails": (r" fails \{[^}\n]*\}", cut),
    "missing_cast": (r" as [iuf](?:8|16|32|64)\b", cut),
    "wrong_number_type": (r"(?<=: )[iu](?:32|64)\b", lambda m, _: {"i": "u", "u": "i"}[m[0][0]] + m[0][1:]),
    "missing_bracket": (r"[)}\]](?=\n)", cut),
    "let_mut_habit": (r"\blet (?=[a-z_]\w* =)", lambda m, _: "let mut "),
    "arrow_habit": (r" => ", lambda m, _: " -> "),
}


def check(root, limit=600, only=None):
    r = subprocess.run(["blood", "check", "--json", "--no-color", *([only] if only else [])], cwd=root, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=limit)
    text = (r.stdout + r.stderr).strip()
    try: text = "\n".join(json.loads(r.stdout)["diagnostics"]) or text
    except (ValueError, KeyError, TypeError): pass
    return r.returncode, text


def main():
    a = argparse.ArgumentParser()
    a.add_argument("root", type=Path); a.add_argument("out", type=Path)
    a.add_argument("--seconds", type=float, default=50); a.add_argument("--seed", type=int, default=1)
    a.add_argument("--patience", type=float, default=25, help="seconds to wait for one check")
    a.add_argument("--narrow", action="store_true", help="check only the broken file: faster in large projects")
    a.add_argument("--only", nargs="*", default=[], help="break files in these folders only")
    a.add_argument("--license", default="unknown"); a.add_argument("--source", default="unknown")
    a = a.parse_args(); rng = random.Random(a.seed)
    code, text = check(a.root)
    if code: raise SystemExit("the package must pass before breaking it:\n" + text[:800])
    files = {}
    for p in a.root.rglob("*.blood"):
        if ".blood" not in p.relative_to(a.root).parts and p.is_file() and p.name not in ("package.blood", "workspace.blood"):
            files[p] = p.read_bytes().decode("utf-8")
    MEMBERS[:] = sorted({w for s in files.values() for w in re.findall(rf"(?<=[a-z0-9_)\]]\.){NAME}(?![\w(.{{<])", s)})
    if a.only: files = {p: s for p, s in files.items() if p.relative_to(a.root).parts[0] in a.only}
    sites = collections.defaultdict(list)
    for p, s in files.items():
        for kind, (pattern, how) in BREAKS.items():
            for m in re.finditer(pattern, s):
                line = s[s.rfind("\n", 0, m.start()) + 1:m.start()]
                if "//" not in line and line.count('"') % 2 == 0: sites[kind].append((p, m, how))
    kinds = [k for k in BREAKS if sites[k]]; done = collections.Counter(); kept = collections.Counter(); slow = 0; used = set()
    end = time.monotonic() + a.seconds
    with a.out.open("w", encoding="utf-8", newline="\n") as out:
        while time.monotonic() < end and kinds:
            for kind in kinds:
                if time.monotonic() >= end: break
                p, m, how = rng.choice(sites[kind]); s = files[p]; new = how(m, rng)
                if new == m[0] or (p, m.start(), new) in used: continue
                used.add((p, m.start(), new))
                broken = s[:m.start()] + new + s[m.end():]
                try:
                    p.write_bytes(broken.encode()); code, text = check(a.root, a.patience, p.relative_to(a.root).as_posix() if a.narrow else None)
                except subprocess.TimeoutExpired: slow += 1; continue
                finally:
                    p.write_bytes(s.encode())
                done[kind] += 1
                if code == 0: continue          # still valid code, so there is nothing to fix
                kept[kind] += 1
                out.write(json.dumps({"kind": kind, "file": p.relative_to(a.root).as_posix(),
                    "line": s.count("\n", 0, m.start()) + 1, "removed": m[0], "inserted": new, "offset": m.start(),
                    "broken": broken, "answer": s, "compiler": text, "source": a.source, "license": a.license}) + "\n")
    code, _ = check(a.root)
    print(f"{sum(done.values())} breaks tried, {sum(kept.values())} refused by the compiler, {slow} skipped as too slow; package restored and passing: {code == 0}")
    for k in kinds: print(f"  {k:24} {kept[k]}/{done[k]} refused, {len(sites[k])} places")


if __name__ == "__main__": main()
