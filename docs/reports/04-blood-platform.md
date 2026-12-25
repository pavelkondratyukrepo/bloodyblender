# Is Blood ready to carry this project?

2026-12-25, Blood 0.0.22 on Windows 11, i7-9700K, RTX 3080 Ti. **[M]** measured here, **[R]** read in docs, source or issues, **[E]** estimate or judgement.
A virus scan used 5-6 of the 8 cores and other agents were working throughout, so **every elapsed time below is provisional**. CPU cycles, memory and correctness results are not affected much.

## Verdict

1. **As a safe product bet, no.** Blood is 13 days old, says it will break compatibility, is experimental on Windows, and still accepts programs that compute wrong answers (one confirmed below).
2. **As a learning project written by agents, yes, with limits.** Speed matched C, checks after an edit took 1-3 seconds from 29k to 348k lines, and the compiler caught most mistakes I seeded.
3. **The "agent-friendly" claim is half true.** Blood's checks help agents. Rust gives most of the same checks (background knowledge, not tested here) with a stable compiler, far more training data and mature 3D libraries. What Blood adds is declared side effects, replaceable services in tests, and very fast rechecks.
4. **Choose it because you want to explore Blood, not because the evidence says it is the best tool.** If finishing matters more, use Rust. If only AI-driven modelling matters, a Blender add-on is the shortest route.
5. **Keep the way out cheap:** heavy geometry and GPU code behind a plain C interface, and file formats that do not depend on Blood.

## Speed against C [M]

Blood against Clang `-O3` with the same algorithm, alternating runs, 10 samples each (`checks/blood-bench/result-1.txt`). Every result hash was identical. CPU cycles are shown as milliseconds at 3.6 GHz.

| Work | Blood CPU min / median | C CPU min / median | Blood/C | Blood/C, earlier run | Elapsed median, Blood vs C (provisional) |
|---|---|---|---|---|---|
| Transform 5M vertices | 8.9 / 9.7 | 8.3 / 8.9 | 1.07 / 1.09 | 1.00 / 0.98 | 25 vs 13 |
| Same, 8 threads | 15.8 / 19.7 | 11.1 / 17.1 | 1.43 / 1.15 | 1.11 / 0.99 | 14 vs 9 |
| Adjacency, 1M triangles, own hash table | 216 / 228 | 234 / 242 | 0.92 / 0.94 | 0.89 / 0.95 | 463 vs 557 |
| Same with the standard `Map` | 403 / 430 | not written | - | - | 779 |
| Compute loop, 1M points | 170 / 172 | 171 / 172 | 0.99 / 1.00 | 1.01 / 1.00 | 372 vs 355 |
| Same, 8 threads | 192 / 192 | 196 / 197 | 0.98 / 0.98 | 0.98 / 0.98 | 99 vs 88 |

- Median load from other programs was 100% in both runs. The 8-thread rows need a quiet rerun; the transform row is limited by memory speed and varies most.
- NumPy, elapsed only: 98 ms for the transform and 903 ms for adjacency (minimums).
- Blood kept its overflow and bounds checks on during these runs.
- Three kernels are not a renderer. Known slow spots [R]: `push` loops are not vectorised (#2467), and large programs lose inlining unless built with `--lto thin` (#3423, one loop 4x slower).
- **Repeated on a quieter PC** (`checks/blood-bench/result-2.txt`, median load from other programs 13 to 19%, 12 runs each). Median time taken, Blood against C: transform 1.08, the same on 8 threads 1.03, adjacency 0.90, compute loop 1.00, the same on 8 threads 0.98. Results were identical. The slow 8-thread transform in the table above came from the busy PC.

## Developer loop [M]

On a copy of the 33k-line demo (29k without test files). The edit was one function body. All provisional.

| Step | Demo | 4 copies, 116k lines | 12 copies, 348k lines |
|---|---|---|---|
| First check | 30 s, 1.2 GB | 157 s, 1.4 GB | 160 s, 1.8 GB |
| Check after an edit | 1.4-2.3 s, 39 MB | 2.2-2.7 s, 43 MB | 2.0-3.0 s, 59 MB |
| All 89 tests after an edit | 44-72 s | - | - |
| One related test file after an edit, C files cached | 10-23 s | - | - |
| Development build after an edit | 24-27 s | - | - |
| Release build after an edit | 19-41 s | 27 s | - |
| First release build | 74 s, 0.9 GB | 201 s, 1.8 GB | - |

- **Set `SOURCE_DATE_EPOCH=1`.** Without it, Windows recompiles every C file on each build (#2071). With it, a development build after an edit took 7-14 s.
- Tests are the slow step: one body edit re-ran 66 of 89 tests. Name the test file while iterating.
- The copies are repeated code, so they show how the tool scales, not how a real design behaves.

## A million lines or more

- **Checking looks fine.** Blood's README claims 3.6M lines of its own code and 0.2 s to check a one-line compiler change [R]. My flat times fit that.
- **Building and testing may not be.** One 298k-line project reports 16-49 GB of memory during code generation, on one thread too, and it ran out on a 62 GB machine (#3265). An app with about 2,400 files ran 2.6 hours without finishing its test build (#4469). Both are open [R]. My 116k-line build peaked at 1.8 GB, so this depends on the code.
- **Extrapolation, not measured:** at 1M lines I expect an edit to check in under 10 seconds and a first check in 5-10 minutes with 3-5 GB of memory on this PC under similar load. Builds are the risk. Split the project into packages early and build each one alone.
- **Many agents:** each needs its own worktree and `.blood` store (0.4-0.5 GB here). Commands sharing one store can cancel each other (#3777, #3159), and the shared worker limit leaks (#1483) [R]. Memory for cold checks and builds, with room for other programs, suggests 3-4 building agents on a 32 GB PC [E].

## Does Blood help an AI agent?

I wrote six programs after reading about 80 kB of guides, plus searches in a 2.2 MB signature list.

| Program | Blood attempts | C attempts |
|---|---|---|
| Benchmarks (about 210 lines), then a version with a C timer | 1, then 1 | 1, then 1 |
| Mesh document: OBJ parsing, typed errors, vertex weld, undo and redo, fake file system, random undo test | **3** | **1**, clean under AddressSanitizer |
| C++ library called through a C interface (DLL, then `.cpp` in the package) | 1, then 1 | - |
| Crash test | 1 | - |

- The two Blood errors: `convention_mismatch` (a list comprehension needed `p.clone()`; the message gave the line and the fix) and `derive_attr` (`[u32; 3]` has no `Show`). Neither version had a logic error the tests could find.
- **So Blood was not easier to write.** This is one agent and small programs; I also wrote the Blood version first, which helps the C one.

The stronger argument is what gets caught [M]:

| Seeded mistake | Blood | C++ with `-Wall -Wextra` |
|---|---|---|
| Use after move, growing a list while looping over it, stale reference, data race, ignored parse failure | all 5 refused at compile time | none reported |
| Missing enum case | refused | warning |
| Hidden file access | refused | cannot be expressed |
| Index out of range | stops with file, line, index and length | printed garbage, exit code 0 |
| Unsigned wrap-around | stops | silent |

**Counter-example, confirmed here:** in `length(v, add(mut v))`, `length` sees `v` after `add` changed it. `check` and `lint` both pass and the program returns 1 instead of 0 (#917, open, P0). An agent has no signal that this is wrong.

**Weighing it [E]:** the checks and fast loop roughly offset the missing training data for small, well-specified modules. They do not offset breakage and the missing libraries in a project this large. The guides must be in every agent's context.

## Stability [R]

- **Releases:** 0.0.19 to 0.0.22 came out within 33 hours, 22-24 December. 0.0.21 and 0.0.22 each list breaking changes; most concern databases, networking and sealed private fields. Windows downloads exist only since 0.0.21.
- **No newer release exists,** but `dev` is already 1,151 commits past 0.0.22. Moving up means installing the new compiler, `blood pkg lock`, fixing what `check` refuses, rebasing any patched `ui` copy, and a full test run. Upgrade on purpose, once per milestone.
- **Open work:** 1,589 open issues, 15 of them P0 and 14 tagged as miscompiles (mostly WebAssembly and ARM), 111 with "Windows" in the title. `SECURITY.md` says the ownership checker "still accepts some unsafe programs".
- **People:** 12 contributors, but one wrote 1,760 of about 2,500 commits and 265 of the last 298 merged pull requests. Effectively one to three people.
- **Windows:** "experimental throughout 0.x". The release job builds the compiler three times on Windows and tries a new program. At 0.0.22, Windows jobs ran only for a few paths and most compiler changes were tested on Linux only. `dev` has since added a nightly run and more paths. The docs say desktop UI and the full test suites passed on "an earlier compiler" and were not rerun.

## GPU on the RTX 3080 Ti

- `pkg/gpu` is an interface plus a simulator: no driver, no pixels. `pkg/shader` handles fragment shaders in a WGSL subset with a limit of 256 loop steps; it does not do compute. Blood does not generate GPU code [R].
- **Vulkan through C calls is the route.** The demo already runs a compute shader this way. Retina (`BenGFly/retina`, MIT) goes further: hardware ray tracing and Intel's denoiser from Blood, reported by its author on Windows with an RTX 5070. Shaders are GLSL. I did not run it [R].
- **Showing the result is the gap.** On Windows, `pkg/ui` cannot accept an app's own D3D12 texture (#4127, open). Pixels go through the CPU, and each upload waits for the GPU (2.5 ms per 1024px image, #4125). The issue author describes a fix of about 40 lines, which means carrying a patched `ui`. This PC has one graphics adapter, so the adapter-mismatch half of that issue does not apply.

## Editor window [R]

- **Present:** several windows, per-monitor scaling, text input with IME, virtual lists, undo in text fields, screen reader support, and tests without a window.
- **Blocking for a 3D editor:** only the left mouse button reaches the app (#168), key releases are not delivered (#2079), and the app freezes while a window is dragged (#2074). I found no docking, tree or splitter control.
- **Verdict:** not good enough today. Fine for a viewer; an editor needs a patched `ui`, or a window layer in C such as SDL with Dear ImGui.

## Other missing pieces

| Need | State on Windows |
|---|---|
| Debugger | `--symbols` writes a PDB with function names; I found no Blood source lines in it [M] |
| Profiler | no CPU sampling (#2688) [R]; `--self-profile` covers the compiler |
| Crash reports | message has file, line and values; stack is bare addresses unless the PDB sits in the current folder [M]. AddressSanitizer builds do not start (#3032) [R] |
| Crash isolation | a trap ends the whole process [M], so run risky tools in a child process and keep a journal |
| C and C++ libraries | works well [M]; static libraries built with `/MT` do not link (#2077) [R] |
| Packages | no registry, Git tags only; about 90 official packages, none for meshes, Embree or USD [R] |
| Antivirus | Defender has flagged Blood's test runner as malware for one user (#5142) [R]; not seen here |

## Making Blood work for this project

| In Blood | In C or C++ behind a small C interface |
|---|---|
| Scene data, IDs, undo journal, operations, dependency graph | Embree (CPU rays), Open Image Denoise |
| MCP server, command line, validation, project files | Manifold (booleans), OpenSubdiv, meshoptimizer, xatlas |
| Mesh editing tools, modifiers, simple file formats | Vulkan setup, GLSL shaders, window and input for now |

I linked only a small stand-in C++ library; none of the named ones was built here.

**Features that help agents most, in order:** `blood check` after each edit; `needs` lines that show what a function can touch; `MemFs` and fake services for tests; random tests with replay tokens; stops with exact values; `blood lint` for code nothing uses.

**House rules**
1. Pin 0.0.22. Set `SOURCE_DATE_EPOCH=1`. Build releases with `--lto thin` once the program is large.
2. Never pass a value and a call that changes it in the same argument list; copy it first (#917).
3. Compare results with a second implementation (Blender or a C library), not only with Blood's own tests.
4. One worktree and one store per agent; commit small packages with their own tests.
5. Stop and reconsider if a compiler bug blocks work for more than a few days, a 100k-line real build passes 8 GB, or an upgrade takes longer than a week.
