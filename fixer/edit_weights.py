"""Change a model by editing its weights directly, without training, and compare that with fair controls.

usage: python edit_weights.py MODEL_DIR PRACTICE.jsonl ASK.jsonl OUT_PREFIX [--minutes 8] [--edits 8]
An edit multiplies what one attention or MLP block adds to the text stream by a factor. Edits are chosen one after another by
how likely they make the right answer on PRACTICE. Then each version answers ASK, and judge_fixes.py scores it. Controls:
  scale   one factor on the final output, which is the same as changing the temperature
  random  as many edits with the same factors, in random places (three draws)
Idea from arXiv 2611.21885; this is our own simpler version, not their method.
"""
import argparse, json, random, time
from try_model import AutoModelForCausalLM, AutoTokenizer, apply_lines, line_prompt, torch, window

FACTORS = (0.0, 0.5, 0.8, 1.25, 1.5)


def right_lines(x):
    b, r = x["broken"].split("\n"), x["answer"].split("\n")
    if len(b) != len(r): return None
    first, last, _ = window(x); c = [i for i in range(len(b)) if b[i] != r[i]]
    return "\n".join(f"{i + 1}| {r[i]}" for i in c) if c and c[0] >= first and c[-1] < last else None


def main():
    a = argparse.ArgumentParser(); a.add_argument("model"); a.add_argument("practice"); a.add_argument("ask"); a.add_argument("out")
    a.add_argument("--minutes", type=float, default=8); a.add_argument("--edits", type=int, default=8); a.add_argument("--batch", type=int, default=6); a = a.parse_args()
    tok = AutoTokenizer.from_pretrained(a.model, local_files_only=True); tok.padding_side = "left"
    model = AutoModelForCausalLM.from_pretrained(a.model, local_files_only=True, dtype=torch.bfloat16).to("cuda").eval()
    read = lambda f: [json.loads(l) for l in open(f, encoding="utf-8")]
    talk = lambda x: tok.apply_chat_template([{"role": "user", "content": line_prompt(x, True)}], tokenize=False, add_generation_prompt=True)
    pairs = [(tok(talk(x))["input_ids"], tok(right_lines(x) + "<|im_end|>")["input_ids"]) for x in read(a.practice) if right_lines(x)]
    pairs.sort(key=lambda p: len(p[0]) + len(p[1]))
    places = [(i, k) for i in range(len(model.model.layers)) for k in ("attention", "mlp")]
    out_of = lambda p: model.model.layers[p[0]].self_attn.o_proj.weight if p[1] == "attention" else model.model.layers[p[0]].mlp.down_proj.weight
    saved = {p: out_of(p).detach().clone() for p in places}

    def use(edits):
        for p in places: out_of(p).data.copy_(saved[p])
        for p, f in edits: out_of(p).data.mul_(f)

    @torch.inference_mode()
    def loss(scale=1.0):
        total = n = 0
        for b in range(0, len(pairs), a.batch):
            part = pairs[b:b + a.batch]; longest = max(len(q) + len(r) for q, r in part)
            ids = torch.tensor([[tok.pad_token_id] * (longest - len(q) - len(r)) + q + r for q, r in part], device="cuda")
            mask = torch.tensor([[0] * (longest - len(q) - len(r)) + [1] * (len(q) + len(r)) for q, r in part], device="cuda")
            keep = max(len(r) for _, r in part) + 1
            logit = model(input_ids=ids, attention_mask=mask, logits_to_keep=keep).logits.float() * scale
            for row, i, (_, r) in zip(logit, ids, part):
                total += torch.nn.functional.cross_entropy(row[-len(r) - 1:-1], i[-len(r):], reduction="mean").item(); n += 1      # each example counts the same
        return total / n

    @torch.inference_mode()
    def answer(name, edits):
        use(edits); rows = read(a.ask)
        with open(f"{a.out}-{name}.jsonl", "w", encoding="utf-8", newline="\n") as out:
            for b in range(0, len(rows), 8):
                part = rows[b:b + 8]; ids = tok([talk(x) for x in part], return_tensors="pt", padding=True).to("cuda")
                g = model.generate(**ids, max_new_tokens=200, do_sample=False, temperature=None, top_p=None, top_k=None, pad_token_id=tok.pad_token_id)[:, ids["input_ids"].shape[1]:]
                for i, x in enumerate(part):
                    first, last, _ = window(x)
                    out.write(json.dumps({"n": b + i, "first": first, "last": last, "reply": apply_lines(x, tok.decode(g[i], skip_special_tokens=True))}) + "\n")

    start = time.monotonic(); base = loss(); one = time.monotonic() - start
    print(f"{len(pairs)} practice examples, {one:.1f}s per try; loss unedited {base:.3f}", flush=True)
    print("scale control:", ", ".join(f"{s}: {loss(s):.3f}" for s in (0.6, 0.8, 1.25, 1.6)), flush=True)
    # one pass over every place and factor, then join the best ones while they still help
    tries = [(p, f) for p in places for f in FACTORS]; random.Random(0).shuffle(tries); seen = []
    for e in tries:
        if time.monotonic() - start > a.minutes * 60: break
        use([e]); seen.append((loss(), e))
    seen.sort(key=lambda s: s[0]); print(f"{len(seen)} of {len(tries)} single edits tried; best:", [(f"{l:.3f}", e) for l, e in seen[:5]], flush=True)
    chosen, now = [], base
    for l, e in seen[:40]:
        if l >= base or len(chosen) == a.edits: break
        if e[0] in [p for p, _ in chosen]: continue
        use(chosen + [e]); v = loss()
        if v < now: chosen, now = chosen + [e], v
    print(f"chosen: {chosen}; loss {now:.3f}", flush=True)
    answer("none", []); answer("edited", chosen)
    for d in range(3):
        rng = random.Random(100 + d); where = rng.sample(places, len(chosen)); e = [(p, f) for p, (_, f) in zip(where, chosen)]
        use(e); print(f"random {d}: loss {loss():.3f}", flush=True); answer(f"random{d}", e)
    print(f"done in {time.monotonic() - start:.0f}s, {torch.cuda.max_memory_allocated() / 1e9:.1f} GB")


if __name__ == "__main__": main()
