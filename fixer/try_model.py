"""Ask a local model to repair broken Blood code. Writes its answers; judge_fixes.py scores them.

usage: python try_model.py MODEL_DIR EXAMPLES.jsonl OUT.jsonl [--guide] [--lines] [--int8] [--limit N] [--temperature 0] [--repetition 1.0]
"""
import argparse, json, os, re, time
os.environ["USE_HUB_KERNELS"] = "0"; os.environ["HF_HUB_OFFLINE"] = "1"     # never fetch extra code or files while running
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

BEFORE, AFTER = 10, 6
GUIDE = """Blood basics: `let x = 1` makes a variable that can change; `let mut` does not exist. Write `mut x` where a call changes x.
A function that can fail says `fails { Error }`, and its call ends with `?`. A function that uses the system says `needs { Service }`.
Passing a value only lends it; write `.clone()` to store a copy. Match arms are `pattern => value`. There is no `as`: convert numbers with `.to_u32()` or `.to_f64()`.
Collections use `.len()`, `.push(x)`, `.is_empty()`."""


def window(example):
    """The lines around the place the compiler names, which is not always where the mistake is."""
    lines = example["broken"].split("\n")
    m = re.search(re.escape(example["file"]) + r":(\d+):\d+", example["compiler"])
    at = int(m[1]) if m else len(lines)
    first = max(0, at - 1 - BEFORE)
    return first, min(len(lines), at + AFTER), at


def line_prompt(example, guide):
    """Ask only for the lines that change. Shorter to write, and harder to answer by copying."""
    first, last, at = window(example); lines = example["broken"].split("\n")
    code = "\n".join(f"{i + 1}| {lines[i]}" for i in range(first, last))
    return ((GUIDE + "\n\n" if guide else "") + "The Blood compiler refused this code:\n\n" + example["compiler"][:900] +
            f"\n\n{example['file']}, with line numbers:\n\n{code}\n\n"
            f"The compiler points at line {at}, but the mistake may be on a nearby line. Fix it with the smallest change. "
            "Reply only with each line that must change, as `number| corrected line`, keeping the indentation. Do not repeat lines that stay the same.")


def apply_lines(example, reply):
    """Turn a line reply into the full window, so judge_fixes.py can score it like any other answer."""
    first, last, _ = window(example); lines = example["broken"].split("\n")
    for m in re.finditer(r"^\s*(\d+)\| ?(.*)$", reply, re.M):
        if first < int(m[1]) <= last: lines[int(m[1]) - 1] = m[2].rstrip("`") if m[2].count("`") % 2 else m[2]
    return "```blood\n" + "\n".join(lines[first:last]) + "\n```"


class Int8Linear(torch.nn.Module):
    """A linear layer kept as 8-bit whole numbers with one scale per row, so a 7B model fits in 12 GB."""

    def __init__(self, weight, bias):
        super().__init__()
        scale = weight.abs().amax(1, keepdim=True).clamp(min=1e-8) / 127
        self.register_buffer("weight", (weight / scale).round().to(torch.int8)); self.register_buffer("scale", scale.half())
        self.register_buffer("bias", None if bias is None else bias.half())

    def forward(self, x):
        return torch.nn.functional.linear(x, self.weight.to(x.dtype) * self.scale, self.bias)


def load_int8(folder):
    """Loads one tensor at a time, straight to the graphics card, so it needs little main memory."""
    from pathlib import Path
    from safetensors import safe_open
    from transformers import AutoConfig
    config = AutoConfig.from_pretrained(folder, local_files_only=True)
    with torch.device("meta"): model = AutoModelForCausalLM.from_config(config, dtype=torch.float16)
    where = {}
    for f in sorted(Path(folder).glob("*.safetensors")):
        h = safe_open(f, "pt", device="cpu")
        for k in h.keys(): where[k] = h
    get = lambda k: where[k].get_tensor(k).to("cuda", torch.float32) if k in where else None
    for name, m in list(model.named_modules()):
        if isinstance(m, torch.nn.Linear):
            parent = model.get_submodule(name.rpartition(".")[0]); w = get(name + ".weight")
            if w is None: w = get("model.embed_tokens.weight")      # some models share these two
            setattr(parent, name.rpartition(".")[2], Int8Linear(w, get(name + ".bias")))
        elif next(m.parameters(recurse=False), None) is not None:
            for k, _ in list(m.named_parameters(recurse=False)):
                setattr(m, k, torch.nn.Parameter(get(f"{name}.{k}").half(), requires_grad=False))
    model.model.rotary_emb = type(model.model.rotary_emb)(config).to("cuda")
    left = [k for k, t in [*model.named_parameters(), *model.named_buffers()] if t.is_meta]
    assert not left, f"not loaded: {left}"
    torch.cuda.empty_cache(); torch.cuda.reset_peak_memory_stats()     # loading needs far more than running
    return model


def prompt(example, guide):
    first, last, at = window(example)
    code = "\n".join(example["broken"].split("\n")[first:last])
    return ((GUIDE + "\n\n" if guide else "") + "The Blood compiler refused this code:\n\n" + example["compiler"][:900] +
            f"\n\nThese are lines {first + 1} to {last} of {example['file']}. The compiler points at line {at}.\n\n```blood\n{code}\n```\n\n"
            "Fix the error with the smallest change. Reply with all of these lines again, corrected, in one ```blood block and nothing else.")


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("examples"); a.add_argument("out")
    a.add_argument("--guide", action="store_true"); a.add_argument("--lines", action="store_true"); a.add_argument("--int8", action="store_true"); a.add_argument("--batch", type=int, default=8); a.add_argument("--limit", type=int); a.add_argument("--temperature", type=float, default=0)
    a.add_argument("--repetition", type=float, default=1.0); a.add_argument("--adapter"); a = a.parse_args()
    torch.manual_seed(0)
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True)
    model = (load_int8(a.model) if a.int8 else AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.float16).to("cuda")).eval()
    tok.padding_side = "left"
    if a.adapter:
        from peft import PeftModel
        model = PeftModel.from_pretrained(model, a.adapter).eval()
    rows = [json.loads(l) for l in open(a.examples, encoding="utf-8")][:a.limit]
    start = time.monotonic(); stopped = 0
    how = dict(do_sample=True, temperature=a.temperature, top_p=0.95) if a.temperature else dict(do_sample=False, temperature=None, top_p=None, top_k=None)
    with open(a.out, "w", encoding="utf-8", newline="\n") as out:
        for b in range(0, len(rows), a.batch):
            part = rows[b:b + a.batch]; ask = line_prompt if a.lines else prompt
            texts = [tok.apply_chat_template([{"role": "user", "content": ask(x, a.guide)}], tokenize=False, add_generation_prompt=True) for x in part]
            ids = tok(texts, return_tensors="pt", padding=True).to("cuda")
            with torch.inference_mode():
                g = model.generate(**ids, max_new_tokens=200 if a.lines else 700, repetition_penalty=a.repetition, pad_token_id=tok.pad_token_id, **how)[:, ids["input_ids"].shape[1]:]
            for i, x in enumerate(part):
                end = [n for n, t in enumerate(g[i].tolist()) if t in (tok.eos_token_id, tok.convert_tokens_to_ids("<|im_end|>"))]; stopped += bool(end)
                raw = tok.decode(g[i], skip_special_tokens=True); first, last, _ = window(x)
                out.write(json.dumps({"n": b + i, "first": first, "last": last, "ended": bool(end), "tokens": end[0] if end else len(g[i]), "raw": raw, "reply": apply_lines(x, raw) if a.lines else raw}) + "\n")
    print(f"{len(rows)} answers in {time.monotonic() - start:.0f}s, {stopped} ended by themselves, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB used")


if __name__ == "__main__": main()
