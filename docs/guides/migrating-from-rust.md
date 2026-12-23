# Migrating from the Rust crate 0.24.0

The Rust crate ends at 0.24.0. The names follow one rule, `Type::method` → `muharrir_<type>_<method>(&record, …)`, and
[the register](../adr/0003-divergences.md) has every difference that a program can see.

| 0.24.0 | Cyrius |
|---|---|
| `eval_f64(s)?` | `muharrir_eval_f64(s, &x, &err)`, which returns a code |
| `eval_or(s, 1.0)` | `muharrir_eval_or(s, 1.0)` |
| `build_hierarchy(&ids, parent, name)` | `muharrir_hierarchy_build(&h, &ids, n, &parent, &name, ctx)` |
| `flatten(&tree)` | not needed: `muharrir_hierarchy_at(&h, i)` for `i` from 0 is the flat list |
| `PropertySheet::new()`, `sheet.push(Property::new(c, n, v))` | `muharrir_sheet_init(&s)`, `muharrir_sheet_push(&s, c, n, v)` |
| `impl Command for Move` | a record and four functions: apply, reverse, describe, drop. See [command_usage.cyr](../examples/command_usage.cyr) |
| `history.execute(cmd, &mut target)?` | `muharrir_command_history_execute(&h, &c, target)` |
| `History::record(source, action, json)` | `muharrir_history_record(&h, source, kind, details, &err)`, with `details` a JSON text |
| `Selection::<u64>::new()` | `muharrir_selection_init(&s, 0)`, or a function that compares two items in place of 0 |
| `toasts.push("Saved", Severity::Info)` | `muharrir_toasts_push(&t, "Saved", MUHARRIR_SEVERITY_INFO)` |
| `PrefsStore::load_or_default(path)` | `muharrir_prefs_load_or_default(path, &prefs, &from_json, &set_default, &err)` |
| `HardwareProfile::detect()` | `muharrir_hw_init(&p)`, `muharrir_hw_detect(&p)` |

## What to look at

- **Values.** Expressions are abaco 2.8's, where 0.24.0 had 1.1's. Most values are the same, some differ in their last digits, and
  they will move again when abaco evaluates exactly. Compare values that you store with a tolerance, or store the text.
- **`%` of a negative number**: `-7%3` is 2 and was -1.
- **Errors.** `sqrt(-1)` is `MUHARRIR_ERR_EXPR_NOT_FINITE`, and an error's text says less: "Parse error" without the reason.
- **Files.** Preferences, recent files, panels, properties, trees and notifications have the same JSON. A file of 0.24.0 loads
  here, and one from here loads there: this was checked with the crate itself, byte for byte.
- **Audit chains.** libro hashes with SHA-256 now, where 0.24.0's used BLAKE3, so an entry's hash is another one.
- **`load_or_default` returns why** it fell back. When the reason is not that the file is missing, ask before you save over it.
