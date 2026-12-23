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
├── expr.cyr          expressions, evaluated by abaco       → dist/muharrir-expr.cyr
├── history.cyr       undo and redo over a libro chain        → dist/muharrir-history.cyr
├── hw.cyr            quality tiers by ai-hwaccel             → dist/muharrir-hw.cyr
└── main.cyr          a stub that shows the project builds
```

All but the last four are `dist/muharrir.cyr`. Names that start with `_` are internal.

## An expression

```
text ──trim, length, refused names──▶ abaco's Evaluator ──▶ a finite f64 ──▶ the value
                                             │
                                             └── a code, an infinity or a NaN ──▶ MUHARRIR_ERR_EVAL_*, MUHARRIR_ERR_EXPR_NOT_FINITE
```

abaco computes in f64s and rounds at every step. [ADR 0002](../adr/0002-expressions-by-abaco.md) says what that means for the error
limit, and how the tests keep count of it.

Two points are easy to break:

- **An evaluator is abaco's memory on the program's heap, and is never freed**, so `src/expr.cyr` keeps those that no call is using.
  Inside an allocation scope (`alloc_push`) it makes a new one and does not keep it: one made there dies with the scope.
- **The name in an error** is found from abaco's tokens and its position, which stops just after the first error.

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
