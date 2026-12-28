# Muharrir architecture

> Shared editor primitives, taken out of salai and informed by rasa, tazama and shruti.

## Modules

```
src/
├── owned.cyr         growing blocks, owned texts and regions of memory, which all the others stand on
├── error.cyr         codes, and an error's text
├── logging.cyr       events by sakshi, with -D MUHARRIR_LOGGING; nothing without it
├── json.cyr          reading and writing records as serde does, on the standard library's bayan
├── hierarchy.cyr     a tree from parent links, in one array
├── inspector.cyr     property sheets
├── command.cyr       reversible commands, compounds, undo and redo stacks
├── notification.cyr  toasts that expire, and a capped log
├── selection.cyr     selection and panel visibility
├── dirty.cyr         unsaved changes
├── recent.cyr        recent files
├── prefs.cyr         JSON preferences: atomic, for the owner only
├── progress.cyr      how far a long operation is, between threads, and asking it to stop
├── clipboard.cyr     the program's own clipboard, by kind; copying as a command
├── keybinding.cyr    keys as texts, actions in contexts, conflicts, the user's changes
├── expr.cyr          expressions, evaluated by abaco       → dist/muharrir-expr.cyr
├── history.cyr       undo and redo over a libro chain        → dist/muharrir-history.cyr
├── hw.cyr            quality tiers by ai-hwaccel             → dist/muharrir-hw.cyr
└── main.cyr          a stub that shows the project builds
```

All but the last four are `dist/muharrir.cyr`. Names that start with `_` are internal.

## An expression

```
text ──trim, length──▶ abaco's Evaluator_eval_exact ──▶ a finite f64 ──▶ the value
                                  │
                                  └── a code, an infinity or a NaN ──▶ MUHARRIR_ERR_EVAL_*, MUHARRIR_ERR_EXPR_NOT_FINITE
```

abaco works the text out with exact fractions and proven bounds, and rounds once
([ADR 0004](../adr/0004-expressions-exact-by-abaco.md)). What a text means is abaco's to say; what its value is, the tests take from a
reference of their own.

Two points are easy to break:

- **An evaluator is abaco's memory on the program's heap, and is never freed**, so `src/expr.cyr` keeps those that no call is using.
  Inside an allocation scope (`alloc_push`) it makes a new one and does not keep it: one made there dies with the scope.
- **An error's name is the evaluator's**, and its place counts from the first byte that abaco read. Both have to be taken before the
  evaluator is given back, and the place moved by the blanks that were cut off.

## The save point

`command` counts the document's place: the commands applied to it, those that the undo stack holds and `base`, those that it does
not hold any more. A save notes the place, and the document is as it was saved whenever the two are the same. A new command after an
undo past the save takes the way back to it away, and then no place is the saved one. The count goes on when old commands leave the
stack, so that a new document of two edits is never taken for a saved one of two edits.

## Threads

A record is for one thread at a time, but for two things. Expressions may be evaluated by several threads at once, each with an
evaluator that it takes out of the pool. And a `MuharrirProgress` is made to be shared: its counters and its state change atomically,
and the first end that is set stays.

## History

The chain only grows, so recording after an undo leaves the undone entries in it. `history` keeps the entries of the active
branch apart. The cursor, undo, redo and the applied entries work on that branch, while the length, the entries and the pages
cover the whole trail:

```
record a, b, c    chain: a b c      branch: a b c
undo, undo        chain: a b c      branch: a|b c      (cursor after a)
record d          chain: a b c d    branch: a d        (b, c abandoned)
```

libro has no function that frees a chain, so a dropped history leaves libro's own small blocks behind
([roadmap](../development/roadmap.md), L2).

## Memory

What muharrir allocates comes from the standard library's freelist through `owned.cyr`; abaco and libro use the heap as well. Each function that allocates asks for what it needs
before it changes anything, so that a failure leaves the record as it was. The suites run with freed memory poisoned, refuse
memory at each allocation in turn, and end by counting the blocks that are left.
