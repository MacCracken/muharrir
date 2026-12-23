# muharrir — Current state

> Refreshed every release. CLAUDE.md holds what lasts (process, rules); this file holds what changes.

## Version

**0.24.0**, and on top of it, unreleased, the port from Rust to Cyrius 6.7.24.

## Source

- 15 modules in `src/`, 4,100 lines with their comments, and four bundles in `dist/`.
- `rust-old/`: the crate at 0.24.0, 4,466 lines, frozen.

## Checks

`scripts/gates.sh` runs them all, and CI runs that script.

- 16 suites on x86_64 Linux (plain, with bounds checks, with logging), aarch64 Linux under qemu and x86_64 Windows under wine.
  None has run on aarch64 hardware or on Windows itself.
- Every public function is called by a suite (`cyrius coverage --exec`).
- Expressions are held to an independent reference on Python integers and MPFR: 1,563 of 2,254 are right to the bit on the three
  targets, and the other 691 are listed in `tests/golden/expr-open.txt`
  ([what they wait for](issues/2026-12-23-abaco-expressions-miss-the-limit.md)).
- 24 benchmarks and two fuzzers.

## Dependencies

- Standard library, for the core bundle.
- abaco 2.8.0 for `expr`, libro 2.15.0 for `history`, ai-hwaccel 2.5.6 for `hw`, all optional.

## Consumers

salai, rasa, tazama and shruti used the Rust crate. None has moved to the Cyrius library.

## Next

See the [roadmap](roadmap.md).
