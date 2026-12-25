"""Collect mistakes nobody planted: a local model writes small Blood programs, and we keep the ones the compiler refuses.

usage: python natural_mistakes.py MODEL_DIR PACKAGE_DIR OUT.jsonl [--int8]
PACKAGE_DIR is a scratch package whose main.blood compiles. `blood` must be on PATH. There is no known right answer,
so judge_fixes.py can only say "compiles"; read those fixes before counting them.
"""
import argparse, json, re
from pathlib import Path
from try_model import GUIDE, load_int8, torch, AutoModelForCausalLM, AutoTokenizer
from make_breaks import check

TASKS = """the sum of a list of i32|the largest value in a list of u64, or none if it is empty|the average of a list of f64|how many even numbers a list holds
a list of u32 reversed|whether a text reads the same backwards|how often each word appears in a text|the first n Fibonacci numbers
the greatest common divisor of two numbers|whether a number is prime|a sorted copy of a list of i32|the dot product of two lists of f64
a struct Point with x and y as f64, and the distance between two points|a struct Box3 with min and max corners, and its volume|an enum Shape with Circle and Rect, and a function for the area
a stack of i32 with push, pop and is_empty|a queue of text with add and take|a 3 by 3 matrix of f64 and multiplying two of them|the transpose of a matrix stored as one list
parsing a text like "3,4,5" into numbers, with an error for bad input|counting the vowels in a text|joining a list of texts with a comma|removing repeated values from a list
the running total of a list|the two numbers in a list that add up to a target|binary search in a sorted list|merging two sorted lists
the triangle area from three points|the bounds of a list of points|the centre of a list of points|a counter struct with add and reset methods
a small bank account with deposit and withdraw, and an error when the money runs out|turning seconds into hours, minutes and seconds|the number of days in a month
a tree of numbers with insert and contains|the normal of a triangle|moving every point in a list by an offset|splitting a list into chunks of n|the median of a list of f64|rolling a list left by n places""".replace("\n", "|").split("|")


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("package", type=Path); a.add_argument("out"); a.add_argument("--int8", action="store_true"); a = a.parse_args()
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True)
    model = (load_int8(a.model) if a.int8 else AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.float16).to("cuda")).eval()
    p = a.package / "main.blood"; good = p.read_bytes().decode()
    if check(a.package)[0]: raise SystemExit("the untouched package must pass first")
    style = "Example of Blood code:\n\n```blood\n" + good + "```\n\n"; kept = passed = 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for task in TASKS:
            ask = f"{GUIDE}\n\n{style}Write a complete Blood file with a function for this: {task}. Add a short `main` that prints a result. Reply with one ```blood block."
            ids = tok(tok.apply_chat_template([{"role": "user", "content": ask}], tokenize=False, add_generation_prompt=True), return_tensors="pt").to("cuda")
            with torch.inference_mode(): g = model.generate(**ids, max_new_tokens=500, do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=tok.pad_token_id)
            m = re.search(r"```\w*\n(.*?)\n[ \t]*```", tok.decode(g[0][ids["input_ids"].shape[1]:], skip_special_tokens=True), re.S)
            if not m: continue
            try: p.write_bytes((m[1] + "\n").encode()); code, text = check(a.package)
            finally: p.write_bytes(good.encode())
            if code == 0: passed += 1; continue
            kept += 1; out.write(json.dumps({"kind": "natural", "task": task, "file": "main.blood", "line": 0, "broken": m[1] + "\n", "answer": good, "compiler": text, "source": "written by " + Path(a.model).name, "license": "test only"}) + "\n"); out.flush()
    print(f"{len(TASKS)} programs asked for, {passed} compiled at once, {kept} refused")


if __name__ == "__main__": main()
