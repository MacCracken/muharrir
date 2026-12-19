# Muharrir Architecture

> Shared editor primitives extracted from salai, informed by rasa, tazama, and shruti patterns.

## Module Map

```
muharrir
├── hierarchy    — generic tree builder (entity trees, layer stacks, track lists)
├── inspector    — property sheet pattern (component info, layer props, track params)
├── history      — undo/redo via libro audit chain (tamper-evident, cursor-based)
├── expr         — expression evaluation via abaco (math in property fields)
├── hw           — hardware detection via ai-hwaccel (quality tiers, GPU info)
├── command      — reversible commands, compounds, undo/redo stacks
├── notification — expiring toasts and a capped notification log
├── selection    — selection tracking and panel visibility
├── dirty        — unsaved-changes tracking
├── recent       — capped recent-files list
├── prefs        — JSON preferences storage (atomic, owner-only)
└── error        — unified error types
```

## Data Flow

```
User Action → History::record() → libro::AuditChain::append()
                                        ↓
                                   BLAKE3 hash chain
                                        ↓
User Undo   → History::undo()  → cursor moves back, returns entry
User Redo   → History::redo()  → cursor moves forward, returns entry
```

The chain is append-only, so recording after an undo leaves the undone entries
in it. `History` keeps the chain indices of the active branch separately; the
cursor, undo, redo and `applied_entries()` work on that branch, while
`entries()`, `page()` and `len()` cover the whole audit trail:

```
record a, b, c    chain: a b c      branch: a b c
undo, undo        chain: a b c      branch: a|b c      (cursor after a)
record d          chain: a b c d    branch: a d        (b, c abandoned)
```

## Consumer Integration

Each consumer (salai, rasa, tazama, shruti) depends on muharrir with the features they need:

```toml
# Game editor, image editor: every module is on by default
muharrir = "0.24"

# Audio DAW (already has its own undo, but wants expr + inspector)
muharrir = { version = "0.24", default-features = false, features = ["expr", "inspector", "hierarchy"] }
```
