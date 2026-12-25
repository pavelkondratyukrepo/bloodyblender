# blood-blender, built and tested on Windows

DRAFT, work in progress. Source: `lassejlv/blood-blender` at `536c3f4` (GPL-3.0). [M] measured here, [C] the project's own claim, [J] judgement.

- [M] `tools/wire` and `blood check` (all packages) pass on Windows without any source change: 369 s, 4.3 GB peak.
- [M] The full app build (2,079 operators, modifiers and nodes) was stopped at 7.6 GB, with 2.9 GB of memory left on this PC. The project's CI says it needs 15 to 18 GB [C].
