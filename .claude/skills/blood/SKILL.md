---
name: blood
description: Write, test, build or debug Blood code in this project. Use before touching any `.blood` file, `package.blood` or `workspace.blood`, when a Blood compiler error needs decoding, or when wrapping a C library for Blood.
---

# Blood in this project

Blood is newer than most training data. Do not write it from memory or by analogy with Rust or Zig.

## Before writing code

1. Read the official skill that ships with our pinned version (0.0.22): `D:/GameDevTools/blood-toolchain/blood/share/blood/skill/SKILL.md`. It is about 4,500 tokens and has the syntax table and everyday signatures.
2. Open the rest only when needed, in the same folder: `references/language.md`, `references/errors.md` (decoding diagnostics), `references/traps.md`, `examples/`.
3. **Search, never read whole:** `std.sig` (0.5 MB) and `pkg.sig` (1.7 MB) hold every exact signature. `blood guide list` shows the built-in topics.

If the official skill and this file disagree about the language, the official one wins. If this file is wrong, fix it.

## Commands

From Git Bash at the project root: `source tools/win-env.sh`. It sets up the compiler and works around the VS 2026 install that Blood rejects.

- Inner loop: `blood test`. Before calling work finished: `blood check`, `blood lint`, and `blood build` for programs.
- Fresh checkout: `blood pkg fetch` first, or `check` fails on a missing package receipt.
- Run slow commands in the background. Resolving packages (`blood pkg lock`) once took 3 min 40 s on this PC, and a first build over a minute.

## Lessons from our own work

Each was seen here on 0.0.22; the reports in `docs/reports/` give the context.

- **A trap ends the process and cannot be caught.** Integer overflow, a bad index and similar bugs exit with code 101 and lose everything in memory. Validate input before arithmetic and indexing, use the `fails` forms (`get_view`, `lookup`) for anything from outside, and never rely on recovering inside the process.
- **`jsonrpc.Handler` cannot do file I/O:** trait methods may not declare `needs`. Use the package's parser with your own loop.
- **Permissions are explicit.** A dependency must be given each capability it uses (`caps: [.Fs, .Stdio, ...]`) in `package.blood`; the error lists what is missing.
- **No `+` on `pkg/math` vectors and no `u128`.** Use the named functions.
- **`Shared<T>` is released by hand and cannot be a `BTreeMap` value.** Keep shared data in one store and refer to it by integer id.
- **C sources need a `windows: Link` block** in `package.blood`, and headers must come from VS 2022.
- **A view cannot be lent out of an `Option` inside a struct** (`view_escapes`). Keep the values in a plain `Vec` with a separate `Vec<bool>` for "in use".
- **An open callback failure (`fails E`) cannot be caught, only forwarded with `?`.** If you must clean up on failure, split the work into steps and let the caller loop.
- **A trailing `;` does not discard a value.** A function without `-> T` that ends in a call returning something is refused; write `let _ = call()`.

## Names agents guess wrong

From our agents' own compiler errors; each right-hand form was checked on 0.0.22.

| Guess | Write |
|---|---|
| `s.to_lower()`, `s.to_lowercase()` | `std.text.lower(s)` |
| `s.to_owned()`, `v.to_vec()` | `s.clone()`, `v.clone()` |
| `v[a..b].clone()` for a `Vec` | `v[a..b].to_vec()` |
| `x as u32` | `x.to_u32()` |
| `let mut x` | `let x` |
| `std.str.from_utf8(b)` | `std.text.from_utf8(b)?` with `fails { std.Malformed }` |
| `let v = [1, 2, 3]` | `let v: Vec<i32> = [1, 2, 3]` for a `Vec`; `[1u64, 2, 3]` is a fixed array |
| `assert(x > 1, "text")` | `assert(x > 1)` |
| `panic("...")`, `std.panic(...)` | Does not exist. Return an error with `fails` |

## Adding to this file

When a Blood problem costs more than one attempt, add one line here: the symptom, then the fix. Only add what was seen to happen, and remove lines that a newer version makes untrue.
