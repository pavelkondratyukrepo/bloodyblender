# Blood error fixer (experiment)

Goal: a small AI model that runs on one PC and repairs Blood code the compiler refuses, while a larger AI does the design and writing.
Status: the practice-material script and a fixed test set exist. **Nothing has been trained.**

## Rules
- **No AI-written fixes as training answers.** Anthropic's terms restrict training on Claude's output. `make_breaks.py` breaks working code with a script and uses the original code as the answer. The source projects may themselves contain AI-written code, so check each one before training.
- **Openly licensed sources only:** start with MIT projects, pinned to a commit, with source and license stored on every example. No unlicensed code.
- Keep whole projects apart for testing, never just other lines of a project it trained on.
- A fix counts when the compiler accepts it **and** the project's tests pass. Compiling alone is not enough.

## First results (2026-12-25)
- On `blood-earcut` (MIT), 57 automatic breaks gave 49 that the compiler refused, in 55 seconds on a busy PC.
- In our own agent logs, 27 of 300 Blood commands were refused (9%), with 60 errors. The most common were wrong types, methods or fields that do not exist, and unknown names. Some came from deliberate tests.
- So the possible gain is modest, and the script needs more breaks of those kinds: it now leans towards simpler slips.

## Is it worth training?
1. Build a fixed test set, including mistakes shaped like the real ones.
2. Measure what we have without training: an untrained small model given the compiler's message and Blood's guide.
3. Train only if there is a clear gap, then compare on projects it has never seen.
4. Keep it only if it saves time or usage in real work. Otherwise write up the result and stop.

### Extra experiment: editing the weights directly
Recent work lets a model patch weights with code instead of training ([UIUC](https://arxiv.org/abs/2611.21885), [MIT](https://rikiyat.github.io/blog/weight-space-programming/), [replication with Claude](https://arxiv.org/abs/2611.20953), [critique](https://arxiv.org/abs/2612.07194)).
- The published language-model gains came from removing a defect, such as endless looping. We found no test that taught new knowledge, so it is unlikely to teach Blood.
- UIUC reports that only a 27B model could edit itself. The 2B model made no useful edit, and 4B and 9B broke themselves. Our model is 1.5B, so a larger model would have to make the edits.
- Try it only if the baseline shows a habit to fix: answers that loop, never stop, or add unwanted text.
- Always compare it with changing the temperature or repetition penalty, with a random edit of the same size, and with normal fine-tuning. In the replication, a temperature-like change alone gave about 30% of the maths gain.
- Pick edits on practice examples only, and score them once on the fixed test set.

Candidate models (Apache-2.0): Qwen2.5-Coder 1.5B (3.1 GB) to prove the steps, then Qwen2.5-Coder 7B (15.2 GB) or Granite 4.1 3B (6.8 GB). Qwen2.5-Coder 3B has a different license.

```
python fixer/make_breaks.py SCRATCH_COPY OUT.jsonl --license MIT --source NAME@COMMIT
```
