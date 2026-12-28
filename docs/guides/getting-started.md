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

### Is there something to save?

When every edit is a command, call `muharrir_command_history_mark_saved` after a save and ask `muharrir_command_history_is_saved`:
undoing back to the saved document makes it saved again. Otherwise `dirty` counts the changes that you tell it of, and an undo is one
more of them.

### Long operations

Give the thread that works and the one that shows it the same `MuharrirProgress`. The work calls `muharrir_progress_advance` after
each step and stops when that returns 0; the window calls `muharrir_progress_fraction` and, for its Cancel button,
`muharrir_progress_cancel`. The work ends it with `muharrir_progress_end`, also after a cancel: only it knows whether it was done
before it looked.

### Cut, copy and paste

`muharrir_clipboard_copy` takes any bytes and a name for what they are, and `muharrir_clipboard_paste` gives them only to who asks for
that name. To make a cut one step of undo, group `muharrir_clipboard_command` with the command that removes the original:
[editing.cyr](../examples/editing.cyr) does.

### Keys

Register every action with its standard key, then read the user's file with `muharrir_keys_from_json`. When a key is pressed,
`muharrir_keys_find` gives the action for the context that has the focus. `muharrir_keys_bind` refuses a key that another action of
the context has and says which. The file holds only what the user has changed.

### Expressions

`muharrir_eval_f64` gives a value or an error, `muharrir_eval_or` a value or yours, and `muharrir_eval_or_parse` tries a text
that is no expression as a plain number, such as `+5`. Angles are in radians: `sin(rad(45))`. A sign binds before `^`, so
`-2^2` is 4, as in 0.24.0. A remainder has the sign of the second number: `-7%3` is 2. A `%` is a percentage at the end of a number, as
in `50%*3`, and a remainder before a number, a name or a parenthesis: `10%(50)` is 10. A text may have up to 1,024 bytes.

The value is the f64 nearest to the exact one: `0.1+0.2` is 0.3, and `0.1+0.2 == 0.3` is 1
([ADR 0004](../adr/0004-expressions-exact-by-abaco.md)). An everyday text takes microseconds. After an error of the text itself
(`muharrir_error_is_eval`) `err.number` is the byte that it is about, for a mark under the field.

Build a program that evaluates expressions with `CYRIUS_DCE=0 cyrius build …`. For x86_64 the dead-code elimination of Cyrius 6.7.24
refuses to write it ("corrupted 1 live function body"), and does so for abaco alone.

Threads may evaluate at the same time. A program that gives its whole heap back with `alloc_reset()` must not evaluate after it.

### Logging

Build with `-D MUHARRIR_LOGGING` and add `sakshi` to the program's `stdlib` list: each operation then writes an event through
sakshi. Without the flag the library has no logging code.

### expr, history and hw

Each is a bundle after the core one, and needs its library in the program's own `cyrius.cyml`: `dist/muharrir-expr.cyr` with abaco
2.11.0, `dist/muharrir-history.cyr` with libro 2.15.0, `dist/muharrir-hw.cyr` with ai-hwaccel 2.6.1. Do not use ai-hwaccel 2.6.0
together with libro: it and patra, which libro brings, both define `_hex_digit`, and one gets the other's. The order of the includes
is in [docs/examples/basic.cyr](../examples/basic.cyr).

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

An expression that is off is abaco's to repair: file it there. When abaco has a new version, move its tag in `cyrius.cyml`, delete
`cyrius.lock`, run `cyrius deps --features expr,history,hw` and then `bash scripts/gates.sh reference`. What abaco adds to its grammar has
to be added to `scripts/oracle/expr_ref.py`, from abaco's documents and not from its code.
