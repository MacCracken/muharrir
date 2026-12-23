# 0003 — The register of what differs from Rust 0.24.0

**Status**: Accepted (rows are added as they are found, never renumbered)
**Date**: 2026-12-22

## Context

The port carries every feature of 0.24.0, but Cyrius is not Rust, and where a result of the crate and the accurate one differ
the accurate one wins ([ADR 0001](0001-cyrius-port.md)). Programs that move need one list of what differs.

## Decision

Every difference that a program can see has a row here, with both values where there are values.

### Expressions

0.24.0 rounds at every step, and so does abaco 2.8.0, on which the port stands ([ADR 0002](0002-expressions-by-abaco.md)). So
the accurate value wins only where abaco has it: 10 of these 56 rows. The rest are filed with abaco. The 0.24.0 column was
measured once, with rustc 1.100.1 on x86_64 Linux, whose `sin` and `exp` are glibc's. The accurate column is computed by
`scripts/oracle/golden.py` from the reference, and the last one is the record in `tests/golden/expr-open.txt`.

<!-- conflicts -->
| Expression | 0.24.0 | Accurate | muharrir on abaco 2.8.0 |
|---|---|---|---|
| `0.1+0.2` | 0.30000000000000004 | 0.3 | 0.30000000000000004 |
| `0.1+0.2-0.3` | 5.551115123125783e-17 | 0 | 5.551115123125783e-17 |
| `1e16+1-1e16` | 0 | 1 | 0 |
| `0.1*3` | 0.30000000000000004 | 0.3 | 0.30000000000000004 |
| `sin(pi)` | 1.2246467991473532e-16 | 0 | 1.2246467991473532e-16 |
| `cos(pi/2)` | 6.123233995736766e-17 | 0 | 6.123233995736766e-17 |
| `tan(pi)` | -1.2246467991473532e-16 | 0 | -1.2246467991473532e-16 |
| `tan(pi/2)` | 1.633123935319537e16 | error: tan produced infinite result | 1.633123935319537e16 |
| `sin(pi/4)` | 0.7071067811865475 | 0.7071067811865476 | 0.7071067811865475 |
| `sin(pi/6)` | 0.49999999999999994 | 0.5 | 0.49999999999999994 |
| `1/sin(pi)` | 8165619676597685 | error: Division by zero | 8165619676597685 |
| `sqrt(2)^2` | 2.0000000000000004 | 2 | 2.0000000000000004 |
| `sqrt(3)^2` | 2.9999999999999996 | 3 | 2.9999999999999996 |
| `sqrt(2)*sqrt(2)-2` | 4.440892098500626e-16 | 0 | 4.440892098500626e-16 |
| `1e308*10/100` | error: result is not a finite number: inf | 1e307 | error: result is not a finite number: inf |
| `1e200*1e200/1e200` | error: result is not a finite number: inf | 1e200 | error: result is not a finite number: inf |
| `1/(1e308*10)` | 0 | 1e-309 | 0 |
| `exp(1000)*0` | error: exp produced infinite result | 0 | error: result is not a finite number: NaN |
| `exp(710)/exp(700)` | error: exp produced infinite result | 22026.465794806718 | error: result is not a finite number: inf |
| `5.5 % 0.1` | 0.0999999999999997 | 0 | 0.0999999999999997 |
| `1 % 0.1` | 0.09999999999999995 | 0 | 0.09999999999999995 |
| `stddev(1e200,-1e200)` | error: stddev produced infinite result | 1e200 | accurate |
| `median(1.7e308,1.7e308)` | error: median produced infinite result | 1.7e308 | error: result is not a finite number: inf |
| `mean(1.7e308,1.7e308)` | error: mean produced infinite result | 1.7e308 | accurate |
| `mean(0.1,0.2,0.3)` | 0.20000000000000004 | 0.2 | accurate |
| `isprime(18446744073709551557)` | 0 | 1 | 0 |
| `isprime(618970019642690137449562111)` | 0 | error: isprime requires an integer below 3317044064679887385961981 | 0 |
| `prevprime(1e20)` | 1.8446744073709552e19 | 1e20 | error: Math error |
| `factorial(170)` | 7.257415615307994e306 | 7.257415615307999e306 | accurate |
| `gcd(1e300,6)` | 3 | 2 | error: Math error |
| `gcd(35.406,4)` | 1 | error: gcd requires integers | accurate |
| `lcm(9007199254740993,2)` | 9007199254740992 | 1.8014398509481984e16 | 9007199254740992 |
| `lcm(e,.5)` | 0 | error: lcm requires integers | accurate |
| `atan2(-0,-1)` | -3.141592653589793 | 3.141592653589793 | -3.141592653589793 |
| `sign(0)` | 1 | 0 | accurate |
| `acosh(1.0001)` | 0.014142017775251545 | 0.014142017775252324 | 0.014142017775251547 |
| `atanh(0.5)` | 0.5493061443340548 | 0.5493061443340549 | 0.5493061443340548 |
| `cosh(710.4)` | 1.6663642832806496e308 | 1.6663642832806875e308 | 1.6663642832806496e308 |
| `sinh(1e-5)` | 1.0000000000166668e-05 | 1.0000000000166666e-05 | 1.0000000000166668e-05 |
| `tanh(1e-5)` | 9.999999999666668e-06 | 9.999999999666666e-06 | 9.999999999666668e-06 |
| `sin(1e308)` | 0.4533964905016491 | -0.7876066562047354 | 0.4533964905016491 |
| `5^e` | 79.43235916621322 | 79.43235916621325 | 79.43235916621317 |
| `min(1,(-8)^0.5)` | 1 | error: result is not a finite number: NaN | accurate |
| `max(1,(-8)^0.5)` | 1 | error: result is not a finite number: NaN | accurate |
| `tan(7*pi/2)` | 2333034193313624 | error: tan produced infinite result | 2333034193313624.5 |
| `factorial(sqrt(3)^2)` | error: factorial requires integer 0..=170 | 6 | error: Math error |
| `fib(sqrt(5)^2)` | error: fibonacci requires integer 0..=93 | 5 | error: Math error |
| `log10(921e4147)` | error: log10 produced infinite result | 4149.9642596301965 | error: result is not a finite number: inf |
| `ln(4^4732)` | error: ln produced infinite result | 6559.944916819322 | error: result is not a finite number: inf |
| `min(10,exp(1194))` | error: exp produced infinite result | 10 | accurate |
| `fract(52^367)` | error: fract produced undefined result (NaN) | 0 | error: result is not a finite number: NaN |
| `round(0.5-2^-60)` | 1 | 0 | 1 |
| `4.35*100` | 434.99999999999994 | 435 | 434.99999999999994 |
| `1.005*1000` | 1004.9999999999999 | 1005 | 1004.9999999999999 |
| `0.7+0.1+0.3` | 1.0999999999999999 | 1.1 | 1.0999999999999999 |
| `100*1.1` | 110.00000000000001 | 110 | 110.00000000000001 |
<!-- /conflicts -->

The accurate answer for `isprime(618970019642690137449562111)` is 1: the number is 2^89 − 1, a Mersenne prime. The reference
stops at 3317044064679887385961981, up to where its test is a proof.

The same in both, though it may surprise: `8^(1/3)` is 2, `round(2.5)` is 3, `-2^2` is 4, `log(8,2)` is refused.

**What abaco 2.8 does otherwise than 1.1**, apart from accuracy:

| # | Expression | 0.24.0 | The port |
|---|---|---|---|
| E1 | `-7%3`: the sign of a remainder | -1, the sign of the first number | 2, the sign of the second. Both are definitions in use, and neither is more accurate |
| E2 | `sqrt(-1)`, `ln(0)` | `MUHARRIR_ERR_EVAL_MATH`'s twin, "sqrt produced undefined result (NaN)" | `MUHARRIR_ERR_EXPR_NOT_FINITE`, "result is not a finite number: NaN" |
| E3 | The text of an error | Says why: "Missing closing parenthesis" | "Parse error" or "Math error" alone; unknown names are given |
| E4 | More than 256 signs, `^` or parentheses one inside another | A value: 1,023 minus signs and a 1 are -1 | "Parse error" |
| E5 | `fib(93)` | 1.2200160415121877e19, which is right | "Math error": abaco stops at 92 |
| E6 | `sigma`, `numdiv`, `mobius`, `carmichael`, `isqrt`, `jacobi`, `modinv`, `modpow` | Unknown functions | Functions: `sigma(6)` is 12 |

### Other numbers

| # | What | 0.24.0 | The port, accurate |
|---|---|---|---|
| N1 | A toast's `progress()`: an f32 from two rounded f32s | a third of the way: 0.33333334 | 0.3333333333333333, the f64 nearest to the exact quotient of the two times in nanoseconds |
| N2 | `gpu_memory_display()` rounds the bytes to an f64 first | 2^53 + 2^28 + 1 bytes: `8388608.2 GiB` | `8388608.3 GiB`, from the exact bytes |

### Behaviour

| # | 0.24.0 | The port |
|---|---|---|
| B1 | `history` links its entries by BLAKE3, libro 0.92's | By SHA-256, as libro 2.15 does. A chain of one does not verify in the other |
| B2 | An action's details are a `serde_json::Value` | They are a JSON text, and one that is not JSON is `MUHARRIR_ERR_JSON` |
| B3 | Panels come in a `HashMap`'s order, another one each run | By name, also in the JSON |
| B4 | On Windows `\` and `/` part a path, and a drive is a prefix | `/` is the only separator everywhere, so that a list of files reads the same on each system. `\` is a letter like any other |
| B5 | `Error::ExprError::NotNumeric` | Not carried: no expression gives one |
| B6 | `Evaluator` is one for each thread | Up to 64 are kept and shared out, one for each call at a time. After `alloc_reset()` a program must not evaluate |
| B7 | `load_or_default` returns the defaults and logs why | It returns the reason too, so that a program can ask before it saves over a file that it could not read |
| B8 | serde reads an enum also as `{"Info":null}` | Only as `"Info"`, the form that both write |
| B9 | serde_json reads a tree nested 128 levels, `{` and `[` both counted | The same number, so a tree in JSON is 63 nodes deep at the most. Building one goes to 512, as before |
| B10 | `binomial`, `choose`, `nextprime` and `totient` are refused | The same, though abaco 2.8's have an end: see the [roadmap](../development/roadmap.md) |
| B11 | ai-hwaccel 1.2 names a device and ranks devices | ai-hwaccel 2.5.6 does: the machine this was written on is `AMD Radeon Graphics (RADV RENOIR)` and was `ROCm GPU (device 0)` |
| B12 | An allocation that fails aborts the process | `MUHARRIR_ERR_OUT_OF_MEMORY`, and nothing has changed. Inside abaco it still ends the program |

### The API

| # | Rust | Cyrius |
|---|---|---|
| A1 | Methods, `new`, `Default`, `Drop` | `muharrir_<type>_<method>(p, …)`, `_init`, `_drop` |
| A2 | `Result<T, E>` | A `MUHARRIR_ERR_*` code, 0 for success; the value through a pointer; and `err: *MuharrirError`, which may be 0, for the text |
| A3 | `Option<T>` | A 1 or 0 and the value through a pointer, or 0 for none |
| A4 | `Command` is a trait with a target and an error of its own type | `MuharrirCommandOps`, a table of four functions. The target is a word, and an error is any code but 0 |
| A5 | `Selection<T: PartialEq>` | Items are words, compared as such or by a function of the caller's |
| A6 | `HierarchyNode` owns its children; `flatten` makes a list | One array in depth-first order, which is the flattened list already: `_first`, `_next` and `_parent` walk it as a tree |
| A7 | `Instant` and `Duration` | Nanoseconds, `clock_now_ns`'s, and an `_at` form of each function that reads the clock |
| A8 | `PathBuf` | Bytes in a `Str`. Two paths are the same when their components are, as in Rust |
| A9 | `T: Serialize` for preferences | Two functions of the caller's, `to_json` and `from_json` |
| A10 | Derived `Clone`, `Debug`, `PartialEq` | Not carried. JSON is the text form |
| A11 | Cargo features for all eleven modules | A build keeps what is called. `expr`, `history` and `hw` are bundles of their own |
| A12 | `tracing` events, always compiled in | The same events with the same fields through sakshi, compiled in by `-D MUHARRIR_LOGGING` |

## Consequences

- **Positive** — A program that moves can read here whether it is touched. [The guide](../guides/migrating-from-rust.md) says
  how to move.
- **Negative** — When abaco evaluates exactly, a value saved before, such as 0.30000000000000004 in a project file, stays as it was
  saved. Only evaluating its expression again will give 0.3.
