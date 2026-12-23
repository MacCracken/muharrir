# An exact evaluator, offered to abaco

`real.cyr` and `expr.cyr` evaluate 0.24.0's expressions exactly and round once, to the nearest f64. They are **no part of the
library**: muharrir's expressions are abaco's ([ADR 0002](../../../docs/adr/0002-expressions-by-abaco.md)). They were written for the
port and are kept for two reasons. They are the implementation offered with abaco's issue
`docs/development/issues/2026-12-23-evaluate-an-expression-exactly-and-round-once.md`. And they check the reference
`../expr_ref.py`: two programs written apart, which have to agree on every row of `tests/golden`
(`bash scripts/gates.sh reference`).

## Method

- **Numbers** are rationals, held exactly, or balls: a midpoint and a radius within which the value is proven to lie
  (`real.cyr`). `+ - * / %`, integer powers, `floor`, `gcd` and the like keep rationals exact. Roots, logarithms and
  trigonometric functions give balls from their series, with the remainder in the radius.
- **Passes.** The expression runs at 128 bits, then 320, then 1,280 and more, until both ends of the ball round to the same f64.
- **Integer arithmetic only**, so every target gives the same bits.

## Equality

`sin(pi)` is 0, but a ball around it only ever says "smaller than 2^-1280". No method decides for every expression with these
functions whether it is zero (D. Richardson, "Some undecidable problems involving elementary functions of a real variable",
*Journal of Symbolic Logic* 33, 1968, 514–520). So on the last pass, and only where a step must choose (a sign, `floor`, a
divisor, a tie), two numbers that agree to 1,100 bits below the smallest number met on the way are taken for equal. This is a
convention and not a proof. Two numbers that differ, and still agree to that many bits, would be taken for equal; none is known
among expressions of 1,024 bytes that were not built for it.

A choice is made against the smallest number *met* in the expression (`MuharrirReal.low`). A radius, or an end of a ball, is not
such a number. Code that computes with ends must put `top` and `low` back as they were, as `_mhr_cmp`, `_mhr_ends` and
`_mhr_hull` do.

## What it refuses

Where neither decides, the answer is code 19, "result cannot be decided exactly", and never a guess. It happens

- when a number past 2^(2^40) turns up and something is still done to it: `cosh(1e16)+4`;
- when a number past 2^2200 or below 2^-2200 turns up, and a step must choose between numbers that only an identity makes equal:
  `max(4, 1e308^-3) + floor(sin(pi))`;
- when a result is nearer than about 2^-2200 to a point where a function ends or two f64s meet: `asin(tanh(1e16))`.

In 61,000 random expressions, of which a fifth put an identity beside something else, 69 were refused, and none of the rest
differed from the reference.

`isprime` and `prevprime` take integers below 3317044064679887385961981 and refuse larger ones. Below it the strong test to the
first 13 prime bases is a proof (J. Sorenson and J. Webster, "Strong pseudoprimes to twelve prime bases", *Mathematics of
Computation* 86, 2017, 985–1003).

`digits.txt` compares constants to 75 places with the On-Line Encyclopedia of Integer Sequences (A000796, A001113, A002162,
A002392, A002193, A049469, A049470): each line gives 0.
