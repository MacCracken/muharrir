# Muharrir

> **Muharrir** (Arabic: محرر — editor/author) — Shared editor primitives for AGNOS creative applications.

Building blocks for editor UIs, in [Cyrius](https://github.com/MacCracken/cyrius): undo and redo, commands, expressions in number
fields, hierarchy trees, property sheets, selection, notifications, recent files, preferences and hardware tiers.

Its goal is accuracy: every number is the exact result rounded once, with the same bits on x86_64 and aarch64 Linux and on
Windows. Expressions, which [abaco](https://github.com/MacCracken/abaco) evaluates, are not there yet: a number that is typed in is
read exactly right, and a calculation can be off in its last digits, as `0.1+0.2` is 0.30000000000000004.
[ADR 0002](docs/adr/0002-expressions-by-abaco.md) says what misses and what is done about it.

It was a Rust crate up to 0.24.0. What differs, with both values, is in [the register](docs/adr/0003-divergences.md), and
[the guide](docs/guides/migrating-from-rust.md) says how to move.

## Consumers

| App | Domain | Uses |
|-----|--------|------|
| [salai](https://github.com/MacCracken/salai) | Game editor | hierarchy, inspector, history, expr, hw |
| [rasa](https://github.com/MacCracken/rasa) | Image editor | history, inspector, hierarchy, hw |
| [tazama](https://github.com/MacCracken/tazama) | Video editor | history, hierarchy, hw, expr |
| [shruti](https://github.com/MacCracken/shruti) | Audio DAW | history, inspector, hierarchy, expr |

## Modules

| Module | Bundle | Names | What it is |
|---|---|---|---|
| `hierarchy` | `muharrir` | `muharrir_hierarchy_*`, `muharrir_node_*` | A tree from parent links: scenes, layers, tracks |
| `inspector` | `muharrir` | `muharrir_sheet_*`, `muharrir_property_*` | A property sheet for a panel |
| `command` | `muharrir` | `muharrir_command_*`, `muharrir_compound_*` | Reversible commands with undo and redo stacks |
| `notification` | `muharrir` | `muharrir_toast*`, `muharrir_notification_*` | Toasts that expire, and a capped log |
| `selection` | `muharrir` | `muharrir_selection_*`, `muharrir_panels_*` | What is selected, and which panels are shown |
| `dirty` | `muharrir` | `muharrir_dirty_*` | Unsaved changes, with a save point |
| `recent` | `muharrir` | `muharrir_recent_*` | A capped list of recent files |
| `prefs` | `muharrir` | `muharrir_prefs_*`, `muharrir_config_dir` | JSON preferences, saved atomically and for the owner only |
| `expr` | `muharrir-expr` | `muharrir_eval_*` | Expressions in property fields, by [abaco](https://github.com/MacCracken/abaco) |
| `history` | `muharrir-history` | `muharrir_history_*` | Undo and redo over [libro](https://github.com/MacCracken/libro)'s tamper-evident chain |
| `hw` | `muharrir-hw` | `muharrir_hw_*`, `muharrir_quality_name` | Hardware and quality tiers, by [ai-hwaccel](https://github.com/MacCracken/ai-hwaccel) |

A build keeps only the functions that a program calls, so the first eight need no switches. The other three are bundles of their
own because each needs its library.

## Quick start

In `cyrius.cyml`, with the tag of a release:

```toml
[deps]
stdlib = ["string", "fmt", "alloc", "vec", "str", "syscalls", "io", "fnptr", "chrono", "bayan", "float_text", "freelist"]

[deps.muharrir]
git = "https://github.com/MacCracken/muharrir.git"
tag = "<version>"
modules = ["dist/muharrir.cyr", "dist/muharrir-expr.cyr"]

# What muharrir-expr stands on. A program without expressions leaves out both.
[deps.abaco]
git = "https://github.com/MacCracken/abaco.git"
tag = "2.8.0"
modules = ["dist/abaco.cyr"]
```

In this repository a program includes the bundles by their paths, each after what it stands on:

```cyrius
include "lib/abaco.cyr"
include "dist/muharrir.cyr"
include "dist/muharrir-expr.cyr"

fn main(): i64 {
    alloc_init();

    # What an artist types into a number field.
    var x: f64 = 0.0;
    var err: MuharrirError;
    muharrir_error_init(&err);
    if (muharrir_eval_f64("(1 + 2) * 2.5", &x, &err) != MUHARRIR_ERR_NONE) { return 1; }
    if (x != 7.5) { return 1; }

    # A sheet of properties for a panel.
    var sheet: MuharrirPropertySheet;
    muharrir_sheet_init(&sheet);
    if (muharrir_sheet_push(&sheet, "Transform", "position", "(1, 2, 3)") != MUHARRIR_ERR_NONE) { return 1; }
    var p = muharrir_sheet_at(&sheet, 0);
    println_str(muharrir_property_value(p));

    muharrir_sheet_drop(&sheet);
    muharrir_error_drop(&err);
    return 0;
}

var r = main();
sys_exit_group(r);
```

More in [getting started](docs/guides/getting-started.md) and in [docs/examples](docs/examples).

## Requirements

Cyrius 6.7.24, the version pinned in `cyrius.cyml`. The core bundle uses the standard library only.

## Development

```sh
cyrius test              # every suite
bash scripts/gates.sh    # everything CI runs: three targets, the reference, bundles, benchmarks, fuzzers
```

See [CONTRIBUTING.md](CONTRIBUTING.md), the [architecture](docs/architecture/overview.md), the
[decisions](docs/adr/README.md) and the [benchmarks against Rust](docs/benchmarks-rust-v-cyrius.md).

## License

GPL-3.0-only
