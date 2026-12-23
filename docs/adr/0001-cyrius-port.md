# 0001 — The Rust crate says what, accuracy says how much

**Status**: Accepted
**Date**: 2026-12-22

## Context

muharrir 0.24.0 is a Rust crate of 4,466 lines with eleven features. It is ported to Cyrius 6.7.24, for programs that are
Cyrius too. The maintainer set the rules of the port:

> The goal of this library is accuracy. The Rust crate says which features to carry over. Where its results and the accurate
> ones differ, accuracy wins. Truth comes from exact mathematics and cited sources, never from an implementation's output. Set
> one error limit for every function and never raise it. Port models documented as simplified as they are, and list better ones
> for later. Slower is acceptable; results must be identical on every target. Bring me each conflict with both values.

## Decision

- **Features.** Every module, public function, test, bench and example of 0.24.0 has its counterpart, or a row in
  [the register](0003-divergences.md). `rust-old/` is the crate as it was, frozen: it says what to carry over, and what it
  computes is never a reference.
- **The error limit is half a unit in the last place, for every function that gives an f64.** Such a result is the exact value
  rounded once to the nearest f64, ties to even. No smaller limit can be held, and it leaves no function a reason for a larger
  one. A toast's progress and the memory shown in GiB meet it: they are quotients of integers, rounded once from exact integers.
  Expressions are abaco's and do not all meet it yet: [ADR 0002](0002-expressions-by-abaco.md) says which, and what was filed.
- **The reference is mathematics.** `scripts/oracle/expr_ref.py` evaluates expressions apart from the port, in Python's exact
  integers and in MPFR's intervals, and says nothing where it cannot prove its answer. No expected value in `tests/` was copied from a run of the port or of the crate.
- **Identical results.** `scripts/gates.sh` runs every suite on x86_64 ELF, aarch64 ELF (qemu) and x86_64 PE (wine), and compares
  the value of every expression in the tables on each. Nine of those differ on aarch64, all of them abaco's (ADR 0002).
- **Bundles.** The eight features without dependencies are one bundle, `dist/muharrir.cyr`, of which a build keeps what a program
  calls. `expr`, `history` and `hw` are bundles of their own after it, on abaco, libro and ai-hwaccel, so that a program pulls
  only what it needs.
- **Memory.** Where Rust aborts when memory runs out, a function returns `MUHARRIR_ERR_OUT_OF_MEMORY` and leaves its arguments
  as they were. What abaco and libro allocate is the exception.

### Simplified models, kept as they are

| Model | What it leaves out | A better one, for later |
|---|---|---|
| Quality tiers, by the memory of the best GPU: 4 GiB, 8 GiB | Speed, features and drivers. A slow card with much memory is Ultra | Tiers from a short measured render, or from the adapter's limits and features |
| `dirty`: a generation counter | Undoing back to the saved state still counts as a change, as each edit and each undo adds one | A save point in the command history, so that undoing to it is clean |
| Trigonometric functions in radians only | An artist types degrees: `sin(45)` is the sine of 45 radians | A degree sign or a mode; `sin(rad(45))` works today |

They are in the [roadmap](../development/roadmap.md) too.

## Consequences

- **Positive** — One rule for every number, which a test can hold to the last bit, and which says of each number that misses it
  that it does.
- **Negative** — Most functions are slower than 0.24.0's: see the [benchmarks](../benchmarks-rust-v-cyrius.md).
- **Negative** — Rust programs cannot use this version. They stay on the crate's 0.24.0, and nothing is published to crates.io
  from here on.

## Alternatives considered

- **A limit of a few units in the last place**, as the science libraries have. They carry models with many steps. Here most
  functions are one step, and `0.1 + 0.2` is within one unit of 0.3 without being what the artist typed.
- **Following 0.24.0 to the bit.** Its values depend on the C library of the system that it was built for.
