"""Repair programs the way a fixer would really be used: fix, check again, fix the next error, until it compiles or gets stuck.

usage: python loop_fix.py MODEL_DIR PACKAGE_DIR EXAMPLES.jsonl OUT.jsonl [--adapter DIR] [--int8] [--batch 8] [--rounds 10]
PACKAGE_DIR is the scratch package used by natural_mistakes.py. Compiling is not the same as being right: read the results.
"""
import argparse, json
from pathlib import Path
from try_model import AutoModelForCausalLM, AutoTokenizer, apply_lines, line_prompt, load_int8, torch, window
from make_breaks import check


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("package", type=Path); a.add_argument("examples"); a.add_argument("out")
    a.add_argument("--adapter"); a.add_argument("--int8", action="store_true"); a.add_argument("--batch", type=int, default=8); a.add_argument("--rounds", type=int, default=10); a = a.parse_args()
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True); tok.padding_side = "left"
    model = (load_int8(a.model) if a.int8 else AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.float16).to("cuda")).eval()
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter).eval()
    p = a.package / "main.blood"; good = p.read_bytes()
    if check(a.package)[0]: raise SystemExit("the untouched package must pass first")
    rows = [json.loads(l) for l in open(a.examples, encoding="utf-8")]
    for x in rows: x.update(start=x["broken"], end="gave up after all rounds", fixes=0, seen=[x["broken"]])
    live = list(rows)
    try:
        for _ in range(a.rounds):
            for b in range(0, len(live), a.batch):
                part = live[b:b + a.batch]
                texts = [tok.apply_chat_template([{"role": "user", "content": line_prompt(x, True)}], tokenize=False, add_generation_prompt=True) for x in part]
                ids = tok(texts, return_tensors="pt", padding=True).to("cuda")
                with torch.inference_mode():
                    g = model.generate(**ids, max_new_tokens=200, do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=tok.pad_token_id)[:, ids["input_ids"].shape[1]:]
                for x, t in zip(part, g):
                    first, last, _ = window(x); old = x["broken"].split("\n")
                    new = "\n".join(old[:first] + apply_lines(x, tok.decode(t, skip_special_tokens=True)).split("\n")[1:-1] + old[last:])
                    if new in x["seen"]: x["end"] = "stuck"; continue       # no change, or going round in circles
                    p.write_bytes(new.encode()); code, text = check(a.package)
                    x["fixes"] += code == 0 or text.split("\n")[0].split(" (main")[0] != x["compiler"].split("\n")[0].split(" (main")[0]
                    x["broken"], x["compiler"] = new, text; x["seen"].append(new)
                    if code == 0: x["end"] = "compiles"
            live = [x for x in live if x["end"].startswith("gave up")]
    finally: p.write_bytes(good)
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for x in rows: out.write(json.dumps({k: x[k] for k in ("task", "end", "fixes", "start", "broken", "compiler")}) + "\n")
    n = lambda e: sum(x["end"].startswith(e) for x in rows)
    print(f"{len(rows)} programs: {n('compiles')} compile, {n('stuck')} stuck, {n('gave up')} still changing; "
          f"{sum(x['fixes'] for x in rows)} times the first error changed or went away")


if __name__ == "__main__": main()
