# Architecture Decision Records

Decisions about muharrir — what we chose, the context, and the consequences we accept. Use these when a future reader would reasonably ask *"why did we do it this way?"*

## Conventions

- **Filename**: `NNNN-kebab-case-title.md`, zero-padded to four digits. Never renumber.
- **One decision per ADR.** If a decision supersedes a prior one, add a new ADR and set the old one's status to `Superseded by NNNN`.
- **Status lifecycle**: `Proposed` → `Accepted` → (optionally) `Superseded` or `Deprecated`.
- Use [`template.md`](template.md) as the starting point.

## ADR vs. architecture note vs. guide

| Kind | Lives in | Answers |
|---|---|---|
| ADR | `docs/adr/` | *Why did we choose X over Y?* |
| Architecture note | `docs/architecture/` | *What non-obvious constraint is true about the code?* |
| Guide | `docs/guides/` | *How do I do X?* |

## Index

- [0001](0001-cyrius-port.md) — The Rust crate says what, accuracy says how much
- [0002](0002-expressions-by-abaco.md) — Expressions are abaco's, and what misses the limit is listed (superseded by 0004)
- [0003](0003-divergences.md) — The register of what differs from Rust 0.24.0
- [0004](0004-expressions-exact-by-abaco.md) — Expressions are exact, and mean what abaco says they mean
