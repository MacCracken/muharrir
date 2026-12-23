# Getting started with muharrir

## In a program

List the library in `cyrius.cyml` as the [README](../../README.md#quick-start) shows, run `cyrius deps`, and call
`alloc_init()` before anything else. These hold for every function:

- **Errors.** A function that can fail returns a code, `MUHARRIR_ERR_NONE` (0) for success. Some also take an
  `err: *MuharrirError` for the text, which may be 0; `muharrir_error_display` writes it out. After a failure the arguments are
  as they were.
- **Memory.** What has an `_init` has a `_drop`, which frees what it holds. Texts are copied in, so the caller's may go. A `Str`
  that a function returns belongs to the record it came from and lasts until that changes.
- **Threads.** A record is for one thread at a time. Two threads, or two programs, may save the same preferences file: each
  save is whole, and the last one stays.
- **Texts.** A literal becomes a `Str` where a function takes one. Elsewhere write `str_from("…")`.

### Undo and redo: which of the two?

`command` keeps commands that can be applied and reversed, and forgets the oldest past its limit. `history` keeps a record of
every action, linked by hashes, and never forgets one: use it where an audit trail matters. They can be used together.

### Expressions

`muharrir_eval_f64` gives a value or an error, `muharrir_eval_or` a value or yours, and `muharrir_eval_or_parse` tries a text
that is no expression as a plain number, such as `+5`. Angles are in radians: `sin(rad(45))`. A sign binds before `^`, so
`-2^2` is 4, as in 0.24.0. A remainder has the sign of the second number: `-7%3` is 2. A text may have up to 1,024 bytes.

A plain number is read exactly right. A calculation is done in f64s, step by step, so `0.1+0.2` is 0.30000000000000004: round what
you show, and compare with a tolerance ([ADR 0002](../adr/0002-expressions-by-abaco.md)).

Threads may evaluate at the same time. A program that gives its whole heap back with `alloc_reset()` must not evaluate after it.

### Logging

Build with `-D MUHARRIR_LOGGING` and add `sakshi` to the program's `stdlib` list: each operation then writes an event through
sakshi. Without the flag the library has no logging code.

### expr, history and hw

Each is a bundle after the core one, and needs its library in the program's own `cyrius.cyml`: `dist/muharrir-expr.cyr` with abaco
2.8.0, `dist/muharrir-history.cyr` with libro 2.15.0, `dist/muharrir-hw.cyr` with ai-hwaccel 2.5.6. The order of the includes is in
[docs/examples/basic.cyr](../examples/basic.cyr).

## In this repository

```sh
cyrius test                                   # every suite
cyrius test tests/expr.tcyr                   # one
cyrius bench tests                            # the benchmarks
bash scripts/gates.sh                         # everything CI runs
bash scripts/gates.sh reference hygiene       # parts of it; its head lists them
cyrius distlib --all                          # write dist/ again, after any change in src/
```

`rust-old/` is the crate at 0.24.0, frozen: it says what to carry over, and never what a number should be.

### Changing a function that computes

1. Say in `scripts/oracle/expr_ref.py` what the exact answer is, apart from the port and from its method.
2. Change `src/`, and run `cyrius distlib --all`.
3. Add the texts to `scripts/oracle/golden.py` and run it. It writes `tests/golden/` and the table in the register.
4. `bash scripts/gates.sh`. A result may be off by half a unit in the last place and no more: a test that fails is right, or its
   source is wrong. The limit is never raised.

An expression that is off is abaco's to repair. `scripts/oracle/open_rows.py` keeps the list of those, and
[the record](../development/issues/2026-12-23-abaco-expressions-miss-the-limit.md) says what to do when abaco has a new version.
