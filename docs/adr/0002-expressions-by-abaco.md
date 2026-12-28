# 0002 — Expressions are abaco's, and what misses the limit is listed

**Status**: Superseded by [0004](0004-expressions-exact-by-abaco.md)
**Date**: 2026-12-23

## Context

0.24.0 evaluates what an artist types into a number field with abaco 1.1. abaco is a Cyrius library now, at 2.8.0, and the rule
of the house is to depend on the AGNOS library.

abaco 2.8.0 does not keep the port's error limit, half a unit in the last place ([ADR 0001](0001-cyrius-port.md)), for two reasons:

- **It rounds at every step**, π and 0.1 included. `0.1+0.2` is 0.30000000000000004 and `sin(pi)` is 1.2246467991473532e-16.
  Better functions would not change this.
- **Its functions are not all correctly rounded**, and eleven of them give other bits on aarch64 than on x86_64: `ln(3)` is
  1.0986122886681098 on one and 1.0986122886681096 on the other.

The port first had an exact evaluator of its own in abaco's place. The maintainer refused that: what abaco lacks is filed with
abaco, and the dependency stays.

## Decision

- **`expr` stands on abaco 2.8.0** and is a bundle of its own, `dist/muharrir-expr.cyr`, as `history` is on libro and `hw` on
  ai-hwaccel. `src/expr.cyr` trims and bounds the text, refuses what 0.24.0 refused, and turns abaco's codes into muharrir's.
- **The limit is not raised.** The accurate answers stay the truth that `tests/golden/expr.txt` holds. The rows that abaco misses
  are in `tests/golden/expr-open.txt`, with what each processor gives. Every other row is held to the bit on every target.
- **The list cannot go stale or grow unseen.** `scripts/gates.sh` fails when a row misses that is not listed, when a listed row
  is right, and when a listed value changes.
- **Five issues are filed with abaco**, and [a record](../development/issues/2026-12-23-abaco-expressions-miss-the-limit.md) here
  says what muharrir is exposed to until they are closed.
- **The exact evaluator is kept outside the library**, in `scripts/oracle/exact`: it is
  offered to abaco, and it checks the reference.

### What meets the limit today

- A plain number, such as `42.5` or `1.7976931348623157e308`: 30,000 of six kinds were read exactly right on both processors.
- 1,563 of the 2,254 expressions in the tables. They were chosen to be hard, so this is no rate for daily use.
- About three in four sums, products and quotients of numbers with up to two decimals. The others are one or two units in the last
  place off, and more where a sum cancels.

## Consequences

- **Positive** — One evaluator for all of AGNOS, and what is repaired there reaches every program.
- **Positive** — `1 + 2 * 3` takes 1.0 µs and `sqrt(sin(pi/4)^2 + cos(pi/4)^2)` 5.3 µs, 4 and 19 times faster than the exact
  evaluator ([benchmarks](../benchmarks-rust-v-cyrius.md)).
- **Negative** — Until abaco is repaired, an expression's error has no bound, and a few give other bits on aarch64. The rule of
  identical results holds for the rest of the library.
- **Negative** — A refused allocation inside abaco ends the program. Everywhere else in the library it is an error code.
- **Neutral** — An evaluator is kept between calls, up to 64 of them, since abaco has no function that frees one. A program that
  calls `alloc_reset()` must not evaluate after it.

## Alternatives considered

- **The exact evaluator in the library.** It holds the limit for whole expressions. It would be a second evaluator beside
  abaco's, in a library for editors, and no other program would have the use of it.
- **Raising the limit for `expr`.** There is no number to raise it to: the error has no bound.
- **Correcting abaco's results here**, by ganita's correctly rounded functions for single calls. It would hide from abaco what
  abaco has to repair, and would not help `0.1+0.2`.
