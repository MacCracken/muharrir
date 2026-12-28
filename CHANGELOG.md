# Changelog

## [0.24.1] - 2026-12-27

muharrir is a Cyrius library now, for Cyrius 6.7.24. Every feature of the Rust crate 0.24.0 is carried over. Where its results
and the accurate ones differ, the accurate ones hold.

### Breaking
- The Rust crate ends at 0.24.0. [Migrating from Rust](docs/guides/migrating-from-rust.md) says how to move, and
  [the register](docs/adr/0003-divergences.md) lists each difference with both values.
- **expr**: stands on abaco 2.11.0 (was 1.1), whose exact evaluation rounds a whole expression once: `0.1+0.2` is 0.3 (was
  0.30000000000000004), `sin(pi)` is 0 (was 1.2246467991473532e-16). `sign(0)` is 0 (was 1), and `gcd` and `lcm` refuse what is no
  integer.
- **expr**: some texts mean something else. A remainder takes the sign of the second number: `-7%3` is 2 (was -1). A `%` before a name
  or a parenthesis is a remainder: `10%(50)` is 10 (was 5). `fract(-1.25)` is 0.75 (was -0.25). `1/ln(0)` is 0 (was an error).
- **expr**: an infinity or a NaN from a function is `MUHARRIR_ERR_EXPR_NOT_FINITE` (was a "Math error"), an error says less about
  its reason, and more than 256 signs, `^` or parentheses one inside another are refused.
- **history**: entries are linked by SHA-256 (libro 2.15), not BLAKE3, and an action's details must be JSON.
- **notification**: a toast's progress is an f64, rounded once.
- **selection**: panels are in the order of their names.
- **hw**: devices are named and ranked by ai-hwaccel 2.6.1.

### Added
- Four bundles: `dist/muharrir.cyr`, on the standard library alone, `dist/muharrir-expr.cyr`, `dist/muharrir-history.cyr` and
  `dist/muharrir-hw.cyr`.
- **progress** module: how far a long operation is, for the thread that does it and the one that shows it, which can ask it to stop.
- **clipboard** module: the program's own clipboard, by kind. Copying can be a command, and grouped with a removal it is a cut that
  one undo takes back, the clipboard's old content included.
- **keybinding** module: actions with their standard keys, by context; the user's own keys, saved as JSON; keys as texts such as
  "Ctrl+Shift+S"; and conflicts, which are refused with the name of the action that has the key.
- **command**: a save point. `muharrir_command_history_mark_saved` notes a save, and `muharrir_command_history_is_saved` is 1 again when
  undo or redo leads back to it.
- **expr**: comparisons, `&&`, `||`, `not`, `if(c, a, b)`, the operators of bits, integers in base 16, 8 and 2, `_` between digits, and
  `binomial`, `choose`, `nextprime` and `totient`, which 0.24.0 refused. Also `gamma`, `lgamma`, `erf`, `erfc`, `cbrt`, `hypot`, `mod`,
  `clamp`, `lerp`, `perm`, `svar`, `sstdev`, `sigma`, `numdiv`, `mobius`, `carmichael`, `isqrt`, `jacobi`, `modinv`, `modpow` and `xor`.
- **expr**: `err.number` is the byte of the text that an error is about. What cannot be decided is `MUHARRIR_ERR_EVAL_UNDECIDED`.
- Results are the same bits on x86_64 and aarch64 Linux and on Windows.
- A failed allocation is an error code, and leaves the arguments as they were.
- **prefs**: `load_or_default` returns why it fell back to the defaults.
- `scripts/gates.sh`: everything CI runs, with an independent reference on exact integers and MPFR.

### Known limits
- **expr**: with this version of Cyrius an x86_64 program that evaluates expressions has to be built with `CYRIUS_DCE=0`: the
  compiler's dead-code elimination refuses to write it.
- **expr**: about one text in 5,000 of those that are made to be hard is refused as undecided, though it has a value.

## [0.24.0] - 2026-12-19

P(-1) hardening pass: toolchain and dependency refresh, full audit, repairs.

### Breaking
- MSRV raised from 1.89 to 1.100.
- `History::applied_entries()` returns `Vec<&AuditEntry>` instead of `&[AuditEntry]`: applied actions are not contiguous in the chain once an undone action has been recorded over.
- `History::cursor()` counts applied actions on the active branch. It used to jump to `len()` on every `record()`.
- `eval_f64()` / `eval_or_parse()` return an error instead of `Ok(NaN)` or `Ok(±inf)`, and reject input longer than `MAX_EXPR_LEN` (1024 bytes).
- `HardwareProfile`: `has_gpu`, `gpu_memory_bytes` and `quality` consider GPUs only. NPUs, TPUs and other AI accelerators no longer count.
- `PrefsStore::save()` rejects data over 1 MiB (which `load()` already refused to read back) and paths that are not regular files.

### Changed
- Dependencies: `abaco` 0.22 → 1.1, `ai-hwaccel` 0.23 → 1.2 (without its CLI dependencies), `libro` 0.22 → 0.92, `criterion` 0.5 → 0.8.
- `libro` now hashes the audit chain with BLAKE3 instead of SHA-256, so entry hashes differ from 0.23.
- `HardwareProfile::device_name` is the marketing name when the driver reports one.
- `abaco` 1.1 adds functions to expression fields: postfix `!`, `fib`, `isprime`, `mean`, `median`, `stddev` and others. `binomial`, `choose`, `nextprime` and `totient` are rejected, because large arguments make them run without bound or overflow.
- `Toasts::gc()` reads the clock once per pass instead of once per toast.
- Benchmarks and examples declare `required-features`, so every feature builds and lints on its own; CI checks each one.

### Fixed
- **history**: undoing, recording a new action and undoing again returned actions that had already been undone, so callers reversed them twice.
- **history**: `page()` panicked when `offset + limit` overflowed.
- **command**: a `CompoundCommand` whose `reverse()` failed part-way stayed half-reversed, and retrying the undo reversed sub-commands twice. It now re-applies them, mirroring the rollback in `apply()`.
- **command**, **notification**, **recent**: a very large maximum (e.g. `usize::MAX` for "unlimited") panicked on allocation.
- **notification**: `NotificationLog` with a cap of 0 kept one entry.
- **hierarchy**: nodes in a parent cycle disappeared. The cycle is now broken at its first member.
- **hierarchy**: duplicate ids doubled the subtree at every level (2ⁿ nodes).
- **hierarchy**: a long parent chain overflowed the stack and aborted the process. Building and flattening are now iterative, and depth is capped at `MAX_DEPTH` (512).
- **hierarchy**: `flatten()` dropped everything below level 512.
- **expr**: long runs of unary signs or `^` overflowed the stack and aborted the process.
- **expr**: `ExprError` exposes the underlying error through `source()`.
- **hw**: memory of several small GPUs was added up to pick the quality tier.
- **prefs**: `save()` truncated the file in place, so a crash or full disk lost all preferences. It now writes a temporary file and renames it.
- **prefs**: the file was readable by other users between creation and the permission change.
- **prefs**: the 1 MiB load limit did not apply to devices and pipes, which report a size of 0.
- **prefs**: `config_dir()` used an empty or relative `XDG_CONFIG_HOME`, putting config files in the working directory.
- **prefs**: `load_or_default()` logs a warning when an existing file is unreadable or corrupt.
- **recent**: one path that is not valid UTF-8 made saving the whole preferences file fail.
- **recent**: loading did not enforce the cap or remove duplicates.
- **recent**: `prune_missing()` removed files it was merely not allowed to check.
- **ci**: the MSRV job and release build ran on stable, because `rust-toolchain.toml` overrode the toolchain they installed.

### Security
- `deny.toml` ignores RUSTSEC-2026-0543 (`chrono` is unmaintained; not a vulnerability). It is pulled in only by `libro`, which has no release without it.

## [0.23.5] - 2026-03-24

### Fixed
- **command**: `CommandHistory::execute()`/`push()` now correctly handle `max_depth=0` (no-op instead of leaking one entry).
- **command**: `with_max_depth()` no longer silently caps VecDeque capacity to 1024 — honors the requested depth.
- **selection**: `select_many([])` no longer risks overflow — uses `checked_sub` for primary index on empty iterators.
- **hierarchy**: `flatten_node()` now bounded to 512 recursion depth — prevents stack overflow on malformed/deeply-nested trees.
- **inspector**: `categories()` uses HashSet for dedup — O(n) instead of O(n²).
- **recent**: `with_max()` no longer silently caps capacity to 100 — honors the requested max.
- **prefs**: `PrefsStore::load()` rejects files larger than 1 MiB to guard against OOM.
- **notification**: `NotificationLog::with_max_entries()` no longer caps capacity to 1024 — honors the requested max.

## [0.23.4] - 2026-03-24

### Added
- `CommandHistory::push()` — record an already-applied command onto the undo stack without executing it, for cases where the caller applies externally and just needs history tracking.

### Removed
- `personality` feature flag and `bhava` dependency — personality/emotion editing belongs closer to consuming crates, not in shared editor primitives.

## [0.23.3] - 2026-03-23

### Added
- **command** module — generic `Command` trait with `apply()`/`reverse()`, `CompoundCommand` for grouped edits with rollback, `CommandHistory` with VecDeque/Vec undo/redo stacks, max-depth eviction, and command preservation on error. Blanket impl for `Box<dyn Command>` trait objects.
- **notification** module — `Toast` with severity-based auto-expiry and progress tracking, `Toasts` manager with GC, `Notification` persistent log entries, `NotificationLog` with capped VecDeque and severity/source filtering.
- **selection** module — generic `Selection<T>` tracker with select/toggle/add/remove/primary, `PanelStates` for string-keyed panel visibility with serde persistence.
- **dirty** module — `DirtyState` generation-based modified tracking with save-point.
- **recent** module — `RecentFiles` capped MRU list with dedup, prune, serde.
- **prefs** module — `PrefsStore` generic JSON load/save with directory creation, Unix 0600 permissions, `config_dir()` XDG resolver.
- `PropertySheet::with_capacity()` for pre-allocation.
- Serde derives on `QualityTier`, `HardwareProfile`, `FlatEntry`, `PropertySheet` (serialize-only).
- Example: `command_usage.rs` demonstrating trait objects, compounds, and audit trail composition.

### Changed
- `Action::kind` changed from `String` to `Cow<'static, str>` — zero-allocation for static kind strings.
- `Action::new()` now takes `&'static str`; `Action::with_kind()` added for dynamic strings.
- `build_hierarchy()` refactored from O(N²) to O(N) via pre-built children map.
- Self-referencing nodes now treated as roots in hierarchy builder.
- `classify_quality()` uses floating-point division (was integer truncation).
- Thread-local `Evaluator` in expr module avoids per-call initialization.
- `CommandHistory::undo()`/`redo()` preserve commands on error (not lost).
- `CompoundCommand` and `CommandHistory` now derive `Clone` (when `C: Clone`).

### Fixed
- `deny.toml` updated for cargo-deny 0.19 format.
- SPDX license identifier updated from deprecated `GPL-3.0` to `GPL-3.0-only`.
- `applied_entries()` defensive bounds check prevents panic on invariant violation.
- `Selection::remove()`/`toggle()` correctly adjust primary index after removal.
- Zero-duration `Toast::progress()` returns 1.0 instead of NaN.

## [0.1.0] - 2026-03-23

### Added
- **hierarchy** module — generic parent-child tree builder with depth-first flattening.
- **inspector** module — `PropertySheet` and `Property` types for editor panels.
- **history** module — undo/redo system backed by `libro` audit chain with tamper-evident verification.
- **expr** module — math expression evaluator via `abaco` (arithmetic, trig, constants).
- **hw** module — hardware capability detection via `ai-hwaccel` with quality tier mapping.
- **error** module — unified error types with `thiserror`.
- Feature-gated architecture — consumers pull only what they need.
- Criterion benchmarks for all modules.
- Integration tests covering cross-module workflows.
- Example: `basic.rs` demonstrating all modules.
