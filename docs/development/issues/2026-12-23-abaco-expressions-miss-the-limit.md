# abaco 2.8.0: expressions miss the error limit — muharrir's exposure

**Status:** 🟡 **OPEN**, waiting for abaco. This is a record of what muharrir is exposed to. The work is in abaco's repository.
**Discovered:** 2026-12-23, on abaco 2.8.0 with cyrius 6.7.24.
**Affects:** `muharrir_eval_f64`, `muharrir_eval_or`, `muharrir_eval_or_parse`, and nothing else in the library.

## Filed with abaco, in `docs/development/issues/`

| File | What | Without it |
|---|---|---|
| `2026-12-23-bump-to-cyrius-6.7.24.md` | The toolchain, and two things that stand in the way | The next row cannot be done |
| `2026-12-23-evaluator-functions-misround-and-differ-by-target.md` | ganita's correctly rounded functions in place of the plain ones | `ln(3)` differs by processor; `x^y` is up to 302 units off |
| `2026-12-23-evaluate-an-expression-exactly-and-round-once.md` | An entry point that rounds once | `0.1+0.2` is 0.30000000000000004 |
| `2026-12-23-evaluator-writes-through-a-refused-allocation.md` | Allocations that are looked at | Memory that runs out ends the program |
| `2026-12-23-an-evaluation-error-has-no-reason.md` | Where an error is, and at which name | The field shows "Parse error" and not why |

## What misses

`tests/golden/expr-open.txt` has every row: 691 of 2,254 expressions that were chosen to be hard.

| Off by | Rows |
|---|---:|
| 1 unit in the last place | 225 |
| 2 to 4 | 33 |
| 5 to 1,000 | 98 |
| more, mostly where a sum cancels, as in `sin(pi)`, or where `%` has another sign | 308 |
| a value where there is none, as for `tan(pi/2)` | 10 |
| no value where there is one, as for `1e308*10/100` | 17 |

Nine of them give other bits on aarch64 than on x86_64.

In daily use, on 1,500 random expressions of each kind, with numbers of up to two decimals, on x86_64:

| Kind | Off | Worst, ulp |
|---|---:|---:|
| `a+b`, `a-b` | 26 % | 205 |
| `a*b` | 27 % | 2 |
| `a/b` | 26 % | 2 |
| `a+b*c`, `(a+b)*c`, `a*b/c` | 33 % | 3 |
| a percentage of a number | 20 % | 2 |
| sine, cosine and tangent of whole degrees | 44 % | 64 |
| `sqrt(a)` | 8 % | 1 |

## When abaco has a new version

1. Its tag in `cyrius.cyml`, and `cyrius deps --features expr,history,hw`.
2. `bash scripts/gates.sh reference`: it names the rows that are right by now.
3. `python3 -I -B scripts/oracle/open_rows.py <x86_64 lines> <aarch64 lines>` writes the list again, from the two files that step 2
   leaves in `build/gates/`, and `scripts/oracle/golden.py` the table in the register.
4. When the list is empty: the list, its script and this record go, and `docs/adr/0002-expressions-by-abaco.md` says so.
