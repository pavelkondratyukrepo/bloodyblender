"""Ask a local model to repair broken Blood code. Writes its answers; judge_fixes.py scores them.

usage: python try_model.py MODEL_DIR EXAMPLES.jsonl OUT.jsonl [--guide] [--limit N] [--temperature 0] [--repetition 1.0]
"""
import argparse, json, re, time
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BEFORE, AFTER = 10, 6
GUIDE = """Blood basics: `let x = 1` makes a variable that can change; `let mut` does not exist. Write `mut x` where a call changes x.
A function that can fail says `fails { Error }`, and its call ends with `?`. A function that uses the system says `needs { Service }`.
Values are moved; write `.clone()` to keep a copy. Match arms are `pattern => value`. Convert numbers with `as u32` or `.to_u64()`.
Collections use `.len()`, `.push(x)`, `.is_empty()`."""


def window(example):
    """The lines around the place the compiler names, which is not always where the mistake is."""
    lines = example["broken"].split("\n")
    m = re.search(re.escape(example["file"]) + r":(\d+):\d+", example["compiler"])
    at = int(m[1]) if m else len(lines)
    first = max(0, at - 1 - BEFORE)
    return first, min(len(lines), at + AFTER), at


def prompt(example, guide):
    first, last, at = window(example)
    code = "\n".join(example["broken"].split("\n")[first:last])
    return ((GUIDE + "\n\n" if guide else "") + "The Blood compiler refused this code:\n\n" + example["compiler"][:900] +
            f"\n\nThese are lines {first + 1} to {last} of {example['file']}. The compiler points at line {at}.\n\n```blood\n{code}\n```\n\n"
            "Fix the error with the smallest change. Reply with all of these lines again, corrected, in one ```blood block and nothing else.")


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("examples"); a.add_argument("out")
    a.add_argument("--guide", action="store_true"); a.add_argument("--limit", type=int); a.add_argument("--temperature", type=float, default=0)
    a.add_argument("--repetition", type=float, default=1.0); a.add_argument("--adapter"); a = a.parse_args()
    torch.manual_seed(0)
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.float16).to("cuda").eval()
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter).eval()
    rows = [json.loads(l) for l in open(a.examples, encoding="utf-8")][:a.limit]
    start = time.monotonic(); stopped = 0
    how = dict(do_sample=True, temperature=a.temperature, top_p=0.95) if a.temperature else dict(do_sample=False, temperature=None, top_p=None, top_k=None)
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for i, x in enumerate(rows):
            text = tok.apply_chat_template([{"role": "user", "content": prompt(x, a.guide)}], tokenize=False, add_generation_prompt=True)
            ids = tok(text, return_tensors="pt").to("cuda")
            with torch.inference_mode():
                g = model.generate(**ids, max_new_tokens=700, repetition_penalty=a.repetition, pad_token_id=tok.eos_token_id, **how)[0][ids["input_ids"].shape[1]:]
            ended = g[-1].item() in (tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>")); stopped += ended
            first, last, _ = window(x)
            out.write(json.dumps({"n": i, "first": first, "last": last, "ended": ended, "tokens": len(g), "reply": tok.decode(g, skip_special_tokens=True)}) + "\n")
    print(f"{len(rows)} answers in {time.monotonic() - start:.0f}s, {stopped} ended by themselves, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB used")


main()
