"""Score answers from try_model.py: put each repair into the project and ask the Blood compiler.

usage: python judge_fixes.py PACKAGE_DIR EXAMPLES.jsonl ANSWERS.jsonl
PACKAGE_DIR must be a scratch copy of the pinned project. `blood` must be on PATH.
exact = the same as the original code. compiles = accepted, but written differently: read these, they may be wrong.
"""
import collections, json, re, subprocess, sys
from pathlib import Path


def check(root):
    return subprocess.run(["blood", "check", "--json", "--no-color"], cwd=root, capture_output=True, timeout=60).returncode == 0


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def main():
    root = Path(sys.argv[1]); examples = [json.loads(l) for l in open(sys.argv[2], encoding="utf-8")]
    answers = [json.loads(l) for l in open(sys.argv[3], encoding="utf-8")]
    if not check(root): raise SystemExit("the untouched project must pass first")
    score = collections.Counter(); kinds = collections.defaultdict(collections.Counter); odd = []
    for a in answers:
        x = examples[a["n"]]; m = re.search(r"```\w*\n(.*)\n[ \t]*```", a["reply"], re.S)  # to the last fence: comments can hold fences too
        lines = x["broken"].split("\n"); fixed = None
        if m: fixed = "\n".join(lines[:a["first"]] + m[1].split("\n") + lines[a["last"]:])
        if fixed is None: r = "no code block"
        elif squash(fixed) == squash(x["answer"]): r = "exact"
        elif squash(fixed) == squash(x["broken"]): r = "unchanged"
        else:
            p = root / x["file"]
            try:
                p.write_bytes(fixed.encode()); r = "compiles" if check(root) else "still broken"
            finally:
                p.write_bytes(x["answer"].encode())
            if r == "compiles": odd.append((a["n"], x["kind"]))
        score[r] += 1; kinds[x["kind"]][r] += 1
    assert check(root), "the project was not restored"
    n = len(answers); print(f"{n} examples: " + ", ".join(f"{k} {v} ({v * 100 // n}%)" for k, v in score.most_common()))
    for k, c in sorted(kinds.items()): print(f"  {k:24} " + ", ".join(f"{r} {v}" for r, v in c.most_common()))
    print("compiles but differs from the original:", odd)


main()
