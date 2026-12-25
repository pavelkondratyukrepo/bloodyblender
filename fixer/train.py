"""Teach a small add-on (LoRA) to repair Blood code. The original model file is not changed.

usage: python train.py MODEL_DIR OUT_DIR EXAMPLES.jsonl [MORE.jsonl] [--minutes 30] [--epochs 2] [--rank 16] [--rate 1e-4]
The answers are original project code, taken from make_breaks.py. Never pass a file made from the test project.
"""
import argparse, json, math, os, random, time
os.environ["USE_HUB_KERNELS"] = "0"; os.environ["HF_HUB_OFFLINE"] = "1"     # never fetch extra code or files while running
import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer
from try_model import line_prompt, window

TEST_PROJECTS = ("bloodvh",)


def pair(x):
    """The question, and the lines that must change. None if a line reply cannot express the fix."""
    if any(x["source"].startswith(t) for t in TEST_PROJECTS): raise SystemExit(f"{x['source']} is kept for testing")
    broken, right = x["broken"].split("\n"), x["answer"].split("\n")
    if len(broken) != len(right): return None
    first, last, _ = window(x); changed = [i for i in range(len(broken)) if broken[i] != right[i]]
    if not changed or changed[0] < first or changed[-1] >= last: return None
    return line_prompt(x, True), "\n".join(f"{i + 1}| {right[i]}" for i in changed)


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("out"); a.add_argument("examples", nargs="+")
    a.add_argument("--minutes", type=float, default=30); a.add_argument("--epochs", type=int, default=2); a.add_argument("--rank", type=int, default=16)
    a.add_argument("--rate", type=float, default=1e-4); a.add_argument("--batch", type=int, default=4); a.add_argument("--longest", type=int, default=1400)
    a = a.parse_args(); random.seed(0); torch.manual_seed(0)
    for f in a.examples:            # refuse test material before anything slow happens
        for l in open(f, encoding="utf-8"): pair(json.loads(l))
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True)
    rows, skipped = [], 0
    for f in a.examples:
        for l in open(f, encoding="utf-8"):
            p = pair(json.loads(l))
            if not p: skipped += 1; continue
            q = tok(tok.apply_chat_template([{"role": "user", "content": p[0]}], tokenize=False, add_generation_prompt=True))["input_ids"]
            r = tok(p[1] + "<|im_end|>")["input_ids"]
            if len(q) + len(r) <= a.longest: rows.append((q, r))
            else: skipped += 1
    random.shuffle(rows); held = rows[:max(8, len(rows) // 20)]; rows = rows[len(held):]
    print(f"{len(rows)} to learn from, {len(held)} held back, {skipped} skipped")
    model = AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.bfloat16).to("cuda")
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False}); model.config.use_cache = False
    model = get_peft_model(model, LoraConfig(r=a.rank, lora_alpha=a.rank * 2, lora_dropout=0.05, task_type="CAUSAL_LM",
                                             target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "up_proj", "down_proj", "gate_proj"]))
    for p in model.parameters():
        if p.requires_grad: p.data = p.data.float()

    def loss_of(part):
        n = max(len(q) + len(r) for q, r in part); pad = tok.pad_token_id
        ids = torch.tensor([q + r + [pad] * (n - len(q) - len(r)) for q, r in part], device="cuda")
        want = torch.tensor([[-100] * len(q) + r + [-100] * (n - len(q) - len(r)) for q, r in part], device="cuda")
        mask = torch.tensor([[1] * (len(q) + len(r)) + [0] * (n - len(q) - len(r)) for q, r in part], device="cuda")
        with torch.autocast("cuda", dtype=torch.bfloat16): return model(input_ids=ids, attention_mask=mask, labels=want).loss

    @torch.no_grad()
    def held_loss():
        model.eval(); v = [loss_of(held[i:i + a.batch]).item() for i in range(0, len(held), a.batch)]; model.train(); return sum(v) / len(v)

    opt = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=a.rate, weight_decay=0.01)
    total = a.epochs * math.ceil(len(rows) / a.batch); step = 0; start = time.monotonic(); seen = []
    print(f"before: loss on held-back examples {held_loss():.3f}; {total} steps planned", flush=True); model.train()
    for epoch in range(a.epochs):
        random.shuffle(rows)
        for i in range(0, len(rows), a.batch):
            used = (time.monotonic() - start) / (a.minutes * 60)
            if used >= 1: break
            done = max(step / total, used); rate = a.rate * min(1, (step + 1) / 20) * max(0.05, 0.5 * (1 + math.cos(math.pi * done)))
            for g in opt.param_groups: g["lr"] = rate
            l = loss_of(rows[i:i + a.batch]); l.backward()
            torch.nn.utils.clip_grad_norm_([p for p in model.parameters() if p.requires_grad], 1.0); opt.step(); opt.zero_grad(set_to_none=True)
            seen.append(l.item()); step += 1
            if step % 50 == 0: print(f"step {step}/{total}, loss {sum(seen[-50:]) / 50:.3f}, {time.monotonic() - start:.0f}s", flush=True)
        print(f"round {epoch + 1}: loss on held-back examples {held_loss():.3f}", flush=True)
    model.save_pretrained(a.out); print(f"saved after {step} steps, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB used")


main()
