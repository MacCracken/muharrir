# Muharrir Roadmap

> Shared editor primitives for AGNOS creative applications.

## Port — what it leaves for later

Better models for those that are kept simplified ([ADR 0001](../adr/0001-cyrius-port.md)):

- [ ] Quality tiers from a short measured render, or from the adapter's limits and features, and not from memory alone
- [ ] A save point in the command history, so that undoing to it makes the document clean
- [ ] Degrees in expressions: a sign or a mode

Expressions, once abaco evaluates them exactly ([ADR 0002](../adr/0002-expressions-by-abaco.md)):

- [ ] An empty `tests/golden/expr-open.txt`, and then without the list
- [ ] `binomial`, `choose`, `nextprime` and `totient`, which 0.24.0 refused because abaco 1.1's could run without end

Upstream, in other repositories:

- [ ] **L1, abaco**: expressions miss the error limit, and a few differ by processor. Five issues are filed there, and
  [the record](issues/2026-12-23-abaco-expressions-miss-the-limit.md) says what each is for
- [ ] **L2, libro**: no function frees a chain or a verification's error, and `entry_new` does not look whether it got its memory
- [ ] **L3, Cyrius's standard library**: `clock_now_ns` makes a system call each time, ten times what the shared page costs;
  `xmkdir_p` reports each failure as the same one
- [ ] **L4, the Cyrius compiler**: `var x: Str = "literal"` at the top level, and a literal returned as a `Str`, stay C strings
  without a warning, and fail when they are used. Since 6.7.20 dead-code elimination refuses some programs that use abaco's
  `is_prime` ("corrupted 1 live function body"); muharrir's own programs build

## Next — Interaction Primitives

- [ ] `clipboard` module — internal typed clipboard with undo integration
- [ ] `keybinding` module — context-sensitive shortcut registry, rebindable, conflict detection
- [ ] `progress` module — cancelable progress handles for long operations

## Future — Document & Polish

- [ ] `document` module — metadata (id, timestamps, name), autosave with recovery
- [ ] Hierarchy improvements — `find_by_id()`, `is_leaf()`, `node_count()`, tree mutation (reparent, insert, remove)
- [ ] Inspector improvements — `get()`, `update_value()` accessors, typed property values
- [ ] Command improvements — `undo_description()`, `redo_description()`, command merging
- [ ] Expression improvements — variable binding `eval_with_vars()`, compiled expressions

## Future — Wishlist

- [ ] `tool` module — abstract tool trait (activate/deactivate/input handling); likely needs a dedicated crate
- [ ] `plugin` module — plugin registry/loading; likely needs a dedicated crate

## Future — Consumer Migration

- [ ] shruti, tazama, rasa and salai on the Cyrius library ([guide](../guides/migrating-from-rust.md))
- [ ] API freeze
- [ ] Full documentation with domain-specific examples

## Moved to ranga

Visual primitives (PixelBuffer, Color, Filter, Geometry, Spatial Selection) belong in ranga, not muharrir.
