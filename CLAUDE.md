# Muharrir — Claude Code Instructions

## Project Identity

**Muharrir** (Arabic: محرر — editor/author) — Shared editor primitives for AGNOS creative applications

- **Type**: Cyrius library, in four bundles
- **License**: GPL-3.0-only
- **Toolchain**: Cyrius, at the version pinned in `cyrius.cyml` (6.7.24)
- **Version**: SemVer 0.D.M pre-1.0, in `VERSION`

Ported from the Rust crate 0.24.0, which is frozen in `rust-old/`: it says which features there are, never what a number is.

## Consumers

salai (game editor), rasa (image editor), tazama (video editor), shruti (audio DAW)

## Accuracy

The goal of this library is accuracy.

- Every function that gives an f64 gives the exact result rounded once: at most half a unit in the last place. **Never raise
  this limit.**
- Truth comes from exact mathematics and cited sources, never from what an implementation puts out, this one included.
- Results are the same bits on every target. Slower is acceptable.
- Expressions are abaco's: it says what a text means, and the reference in `scripts/oracle/` what its value is. A value that differs
  is filed with abaco. What abaco cannot decide is an error, never a guess.
- What differs from 0.24.0 has a row in `docs/adr/0003-divergences.md`, with both values.
- Models documented as simplified stay as they are; better ones are listed in the roadmap.

## Architecture

```
muharrir/
├── cyrius.cyml, cyrius.lock   # manifest and lock; lib/ holds what they resolve (never edit it)
├── src/                       # a module per file, listed in docs/architecture/overview.md
├── dist/                      # the bundles that programs use, written by `cyrius distlib --all`
├── tests/                     # *.tcyr suites, *.bcyr benchmarks, *.fcyr fuzzers, core.cyr helpers, golden/ tables
├── scripts/                   # gates.sh, bench-history.sh, version-bump.sh, oracle/ (the reference, in Python)
├── docs/                      # adr/, architecture/, guides/, examples/, development/
└── rust-old/                  # the crate at 0.24.0, frozen
```

`expr` (on abaco), `history` (on libro) and `hw` (on ai-hwaccel) are bundles of their own. Everything else needs the standard library only.

## Development Process

### P(-1): Hardening (before any new features)

1. Test + benchmark sweep of existing code
2. Cleanliness check: `bash scripts/gates.sh hygiene build`
3. Get baseline benchmarks (`./scripts/bench-history.sh`)
4. Initial refactor + audit (performance, memory, security, edge cases)
5. Cleanliness check — must be clean after audit
6. Additional tests/benchmarks from observations
7. Post-audit benchmarks — prove the wins
8. Repeat audit if heavy

### Development Loop (continuous)

1. Work phase — new features, roadmap items, bug fixes
2. `cyrius distlib --all` after any change in `src/`; it exits 1 for the three bridges, and `cyrius distlib --check` must pass
3. Cleanliness check: `bash scripts/gates.sh hygiene build`
4. Test + benchmark additions for new code
5. Run benchmarks (`./scripts/bench-history.sh`)
6. Audit phase — review performance, memory, security, throughput, correctness
7. The whole gate: `bash scripts/gates.sh`. Its parts can run side by side, but for `alone`
8. Deeper tests/benchmarks from audit observations
9. Run benchmarks again — prove the wins
10. If audit heavy -> return to step 6
11. Documentation — update CHANGELOG, roadmap, state.md, docs
12. Return to step 1

### Key Principles

- **Never skip benchmarks.** Numbers don't lie. The CSV history is the proof.
- **Tests + benchmarks are the way.** Minimum 80%+ coverage target.
- **Own the stack.** If an AGNOS library wraps an external one, depend on the AGNOS library. Where one falls short, file an issue
  in its `docs/development/issues/` and keep the dependency.
- **No magic.** Every operation is measurable, auditable, traceable.
- **`#must_use`** on functions whose result is all they do, **`#pure`** where it holds.
- **Refuse, don't abort.** Every allocation can fail: return a code and leave the arguments as they were.
- **Borrow when you can, allocate only when you must.**
- **Arrays over maps** — when indices are known, direct access beats hashing.
- **Optional dependencies are bridge bundles** — consumers pull only what they need.
- **An event for every operation** — through sakshi, with `-D MUHARRIR_LOGGING`.

## DO NOT

- **NEVER use `gh` CLI** — use `curl` to GitHub API only
- Do not add unnecessary dependencies — keep it lean
- Do not abort or exit in library code
- Do not skip benchmarks before claiming performance improvements
- Do not raise the error limit, and do not copy an expected value from a run
- Do not edit `lib/`, `dist/` or `tests/golden/` by hand, nor anything in `rust-old/`
- Do not commit `build/`, `target/` or `Cargo.lock`
