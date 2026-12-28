# muharrir — Current state

> Refreshed every release. CLAUDE.md holds what lasts (process, rules); this file holds what changes.

## Version

**0.24.1**, 2026-12-27: the first version in Cyrius (6.7.24). 0.24.0 was the last in Rust.

## Source

- 18 modules in `src/`, 4,950 lines with their comments, and four bundles in `dist/`.
- `rust-old/`: the crate at 0.24.0, 4,466 lines, frozen.

## Checks

`scripts/gates.sh` runs them all, and CI runs that script.

- 19 suites, 68,602 checks, on x86_64 Linux (plain, with bounds checks, with logging), aarch64 Linux under qemu and x86_64 Windows under wine.
  None has run on aarch64 hardware or on Windows itself.
- Every public function is called by a suite (`cyrius coverage --exec`).
- Expressions are held to an independent reference on Python integers and MPFR: no value differs, on the three targets, in 3,138
  texts of the tables, nor on x86_64 in 14,000 random ones. One of the first and three of the second are refused as undecided.
- 27 benchmarks and two fuzzers.

## Dependencies

- Standard library, for the core bundle.
- abaco 2.11.0 for `expr`, libro 2.15.0 for `history`, ai-hwaccel 2.6.1 for `hw`, all optional: the latest of each on
  2026-12-27.

## Consumers

salai, rasa, tazama and shruti used the Rust crate. None has moved to the Cyrius library.

## Next

See the [roadmap](roadmap.md).
