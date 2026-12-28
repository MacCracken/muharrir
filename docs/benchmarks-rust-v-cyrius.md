# Benchmarks: 0.24.0 in Rust and the port

The 24 benchmarks of 0.24.0's `benches/benchmarks.rs`, with the same work in `tests/core.bcyr` and `tests/bridges.bcyr`.

| Benchmark | Rust 0.24.0 | Cyrius | Cyrius / Rust |
|---|---|---|---|
| `hierarchy_flat_100` | 18.8 µs | 38.1 µs | 2.0 |
| `hierarchy_deep_20` | 5.2 µs | 8.0 µs | 1.5 |
| `hierarchy_tree_1000` | 206.7 µs | 465.3 µs | 2.3 |
| `flatten_50_nodes` | 3.4 µs | 1.2 µs | 0.3 |
| `property_sheet_build_20` | 1.8 µs | 6.0 µs | 3.3 |
| `eval_arithmetic` | 361 ns | 2.4 µs | 6.6 |
| `eval_complex` | 1.4 µs | 48.0 µs | 34 |
| `command_execute_100` | 414 ns | 12.0 µs | 29.1 |
| `command_push_100` | 245 ns | 10.6 µs | 43.5 |
| `command_undo_redo_cycle` | 9 ns | 140 ns | 15.9 |
| `command_compound_10` | 189 ns | 625 ns | 3.3 |
| `toast_push_gc_100` | 9.7 µs | 85.4 µs | 8.8 |
| `toast_gc_100` | 562 ns | 1.8 µs | 3.3 |
| `notification_log_push_100` | 6.5 µs | 23.9 µs | 3.7 |
| `selection_toggle_100` | 8.3 µs | 17.0 µs | 2.0 |
| `selection_select_many_1000` | 154.9 µs | 1.5 ms | 10.0 |
| `selection_contains_in_100` | 36 ns | 375 ns | 10.5 |
| `recent_add_20` | 11.8 µs | 38.9 µs | 3.3 |
| `prefs_save` | 29.2 ms | 28.2 ms | 1.0 |
| `prefs_load` | 17.2 µs | 37.3 µs | 2.2 |
| `history_undo_redo_cycle` | 9 ns | 26 ns | 2.8 |
| `history_applied_entries_100` | 815 ns | 1.6 µs | 1.9 |
| `history_record` | 2.0 µs | 6.5 µs | 3.3 |
| `hw_detect` | 2.0 ms | 56.5 ms | 27.9 |

**How it was measured.** On 2026-12-22, on one 16-core x86_64 Linux machine that other programs kept busy (a load of 35), so
read the ratios as rough. Three rounds of each, one after the other; the time is the fastest run of all three. Rust: rustc
1.100.1, `--release`, criterion 0.8. Cyrius: 6.7.24, `cyrius bench tests`. On a quieter machine most of the
port's times were about half of these. The port's two times for expressions are from 2026-12-27, on abaco 2.11.0 and at a load of 9;
in the same rounds they were 558 ns and 3.1 µs on abaco 2.8.0.

**What the numbers say.**

- **Expressions** are abaco's in both, 2.11.0 for the port and 1.1 for the crate. The port's are worked out exactly and rounded once
  ([ADR 0004](adr/0004-expressions-exact-by-abaco.md)), which is what the time is for: the crate rounds at every step, and gives
  0.30000000000000004 for `0.1+0.2`.
- **`toast_push_gc_100`** reads the clock 101 times. Cyrius's standard library does that with a system call, 1.0 µs on this
  machine at the time, and Rust's through the page that Linux shares with programs, 0.09 µs.
- **`selection_select_many_1000`** compares 500,000 pairs of words, in both. rustc makes tighter loops than Cyrius, which shows
  in `selection_contains_in_100` as well.
- **`hw_detect`** is another library: ai-hwaccel 2.5.6 for the port when this was measured, 2.6.1 now, and 1.2 for the crate.
- **`prefs_save`** waits for the disk in both: they write a file, sync it and rename it.

**What 0.24.0 does not have**, on 2026-12-27, the fastest run of three rounds at a load of 9:

| Benchmark | Cyrius | What it does |
|---|---|---|
| `clipboard_copy_8000` | 1.6 µs | Copies 8,000 bytes in place of 8,000 others |
| `keys_find_in_200` | 2.0 µs | Looks a key up that none of 200 actions has, in a context and then everywhere |
| `progress_advance` | 18 ns | Adds a unit and asks whether to go on |

`scripts/bench-history.sh` records the port's times over the versions. It was changed for this port, and histories written for
the crate hold criterion's estimates and not the fastest run.
