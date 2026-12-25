# Blood error fixer (experiment)

Goal: a small AI model that runs on one PC and repairs Blood code the compiler refuses, while a larger AI does the design and writing.
Status: the practice material, a fixed test set, scoring and training scripts exist. A trained 1.5B model does very well on planted mistakes. **On mistakes nobody planted it did badly: 3 of 40 programs repaired, against 7 for an untrained 7B.** Not worth connecting to agents.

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

## Test design
| Use | Project | License |
|---|---|---|
| Training | `basalt@2dde37e`, `bgpu@7bcc2f3` | MIT |
| Choosing prompts and settings | `blood-earcut@532005a` | MIT |
| Final score only | `bloodvh@c073007`, 51 examples, seed 100, `src` and `bench` only | MIT |

`train.py` refuses the test project. None of these projects names Claude or another AI in its commits, which does not prove that none was used. blood-earcut and bloodvh share an author, so blood-earcut is not used for training.

## Scores before training
On the 51 test examples. "Compiles" means the compiler accepted a fix that differs from the original; these still need the project's tests.

| Model | Cheat sheet | Exact | Compiles | Unfixed |
|---|---|---|---|---|
| Qwen2.5-Coder 1.5B, rewrites the block | no | 2 | 3 | 46 |
| Qwen2.5-Coder 1.5B, rewrites the block | yes | 5 | 1 | 45 |
| Qwen2.5-Coder 1.5B, changed lines only | yes | 6 | 1 | 44 |
| **Qwen2.5-Coder 7B in 8-bit, changed lines only** | yes | **15** | 4 | 32 |

- In 5 of the 51, the mistake is outside the lines shown to the model, so about 46 is the most it can be expected to fix.
- The scorer was checked with known answers: 51 of 51 for the original code, 0 of 51 for the unfixed code. That check found and fixed a scorer bug.
- Asking only for the changed lines scored about the same on practice examples and was faster (4 of 52 exact, against 3 of 32), so later runs use it.
- On those practice examples the 7B model repaired 13 of 52 exactly, against 4 for the 1.5B.
- 51 examples is a small test: a difference of two or three could be chance.
- It ended its answers by itself in 100 of 102 runs, so looping is not its problem. Weight editing has mostly helped with looping.

## First trained model (`small-v1`)
Qwen2.5-Coder 1.5B with a LoRA add-on of rank 16, trained for 25 minutes on an RTX 3080 Ti: 436 steps over 1,699 examples, about one pass.

| Same 51 test examples | Exact | Compiles | Unfixed |
|---|---|---|---|
| 1.5B before training | 6 | 1 | 44 |
| 7B, untrained | 15 | 4 | 32 |
| **1.5B after training** | **36** | 1 | 14 |

- No test file is in the training set. One corrected line also appears there: a lone `}`.
- **This overstates its real use.** The training and test mistakes come from the same script, so the model has partly learned what that script does. Test mistakes nobody planted before trusting it.
- Still weak: missing `?`, missing `.clone()`, `mut` parameters, and anything outside the lines it is shown.
- The model is not published.

## Mistakes nobody planted
The untrained 7B wrote 40 small programs, and Blood refused all 40. Each model then got one try at each program.

| Model | Now compiles |
|---|---|
| 1.5B untrained | 0 of 40 |
| 1.5B after training (`small-v1`) | 1 of 40 |
| 7B untrained | 4 of 40 |

So the 36 of 51 above does **not** carry over to these. Two things made this test harsher than real use, and both were redone below:
- Most programs seem to hold several mistakes and Blood reports only the first, so one try is rarely enough. `loop_fix.py` repeats until the program compiles or the model is stuck.
- **Our cheat sheet was wrong.** It told every model to convert numbers with `as u32`, which Blood does not have, and that passing a value uses it up, which it does not. All scores above used that sheet where they say "cheat sheet", and `small-v1` was trained with it. It is corrected now.

## Redone with the corrected sheet and a repair loop
`small-v2` is the same training again with the corrected sheet. The 40 programs were written again too, so this table cannot be compared line by line with the one above.

| Model | Planted, exact of 51 | Unplanted, compiles of 40 | Times the first error changed or went away |
|---|---|---|---|
| 1.5B untrained | 4 | 0 | 2 |
| **1.5B trained (`small-v2`)** | **34** | 3 | 32 |
| 1.5B trained with the wrong sheet (`small-v1`) | 36 | 3 | 35 |
| 7B untrained | 16 | **7** | 52 |

- The wrong sheet made no clear difference: 34 against 36 is within chance.
- Training taught `let mut` to `let`, which was among the planted mistakes, and little that was not. 13 of the 40 programs ended at `fn main needs`, where `()` is missing: a mistake our script does not make on purpose.
- In many of these errors the compiler already says what to write, so a few fixed rules might do as well as a model. Not tested.

## Editing the weights directly
`edit_weights.py` tried 280 single edits on the untrained 1.5B: switching off, weakening or strengthening one attention or MLP block. It then joined the eight that together made the right answers most likely on the practice examples.

| Version | Practice loss (lower is better) | Test, exact of 51 | Broken code returned unchanged |
|---|---|---|---|
| Unedited | 0.462 | 4 | 31 |
| **Edited** | **0.347** | **4** | 27 |
| Same number of edits in random places, three draws | 0.595 to 0.648 | 5, 1, 1 | 18, 35, 13 |

**It did not help.** The edits fitted the practice examples and nothing more. Changing the output scale, which is like changing the temperature, did not lower the loss at any of the four values tried. This is one small model and our own simpler method, not the published one, so it says little about their results. Training for 25 minutes reached 34.

## Is a fixer worth it for us?
Probably not now. In 13 agent logs we found 55 different compiler errors, mostly wrong types, wrong names and wrong methods. Some, such as a field that does not exist, need knowledge of the project rather than of Blood. We did not measure how long each took to fix. A short table of wrong names went into our Blood skill instead.

To make a better one: plant the mistakes that models really make, take the test programs from a different set of tasks, and compare against fixed rules.
