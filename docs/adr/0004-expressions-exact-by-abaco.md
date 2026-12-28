# 0004 — Expressions are exact, and mean what abaco says they mean

**Status**: Accepted
**Date**: 2026-12-27

## Context

[ADR 0002](0002-expressions-by-abaco.md) put expressions on abaco 2.8.0, which rounded at every step, and listed the 691 of 2,254
test texts that missed the library's error limit. abaco has since closed the five issues that were filed with it. From 2.9.0 on
`Evaluator_eval_exact` takes a text for the real number that it describes and rounds that number once. It also says where an error is,
and gives a code when memory runs out.

What was left were not wrong values but other meanings. The reference still read a text as abaco 1.1 did, and abaco 2.11 reads some
of them otherwise: `-7%3`, `6%pi`, `fract(-1.25)`, `pi!`, `0x10`.

## Decision

- **`muharrir_eval_f64` calls `Evaluator_eval_exact`**, on abaco 2.11.0. The error limit, half a unit in the last place, holds for
  every expression that has a value, with the same bits on every target.
- **What a text means is abaco's to say**: its grammar, its functions and where each is defined. What the value then is comes from
  the reference, `scripts/oracle/expr_ref.py`, which was written anew for abaco 2.11's grammar and all of its functions. It shares no
  code with abaco: a parser of its own, exact fractions, number theory on Python's integers, and MPFR.
- **What cannot be decided is an error**, `MUHARRIR_ERR_EVAL_UNDECIDED`, and never a guess. The tests allow it for one text in 500 of
  those that were made to be hard. It was 1 of 3,138 in the tables and 3 of 14,000 random ones.
- **There is no list of open rows any more.** The gate fails on any value that differs.
- **The exact evaluator in `scripts/oracle/exact` is gone.** It was kept to be offered to abaco, whose `src/real.cyr` began with it,
  and to check the reference, which abaco does now.
- **`binomial`, `choose`, `nextprime` and `totient` are evaluated.** 0.24.0 refused them because abaco 1.1's could run without end.
  The slowest text of them that was found takes 8 ms.
- **An error carries its place**: `err.number` is the byte of the text that it is about, and -1 when it has none.

## Consequences

- **Positive** — `0.1+0.2` is 0.3, `sin(pi)` is 0, and `1e308*10/1e307` is 100.
- **Positive** — A field can mark the place of an error, and a refused allocation inside abaco does not end the program.
- **Negative** — It takes longer: `1 + 2 * 3` 2.4 µs, from 0.6, and `sqrt(sin(pi/4)^2 + cos(pi/4)^2)` 48 µs, from 3.1. A text of 1,024
  bytes that was written to be slow is stopped after about two seconds.
- **Negative** — With Cyrius 6.7.20 to 6.7.24 the compiler's dead-code elimination refuses to write an x86_64 program that evaluates
  expressions ("corrupted 1 live function body"). Such a program is built with `CYRIUS_DCE=0` and is larger. It is never a wrong
  program: the build fails.
- **Neutral** — Some texts have another value than in 0.24.0 because they mean something else. Each is in
  [the register](0003-divergences.md), E1 to E13, with both values.
- **Neutral** — An evaluator is still kept between calls, up to 64 of them. For everyday texts one takes about 160 KiB; the heaviest
  text that abaco knows of leaves 53 MB in it.

## Alternatives considered

- **`Evaluator_eval`, whose functions are correctly rounded since abaco 2.9.0.** It is four to fifteen times faster, and has no error
  bound for a whole expression.
- **Keeping 0.24.0's meanings** by rewriting the text before abaco sees it. It would be a second parser beside abaco's, and the same
  text would mean one thing in an editor and another in a calculator.
