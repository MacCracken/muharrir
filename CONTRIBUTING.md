# Contributing to muharrir

Thank you for considering a contribution! This document covers the development
workflow, coding standards, and review process.

## Development Setup

```bash
# Clone the repository
git clone https://github.com/MacCracken/muharrir.git
cd muharrir

# The toolchain, at the version that cyrius.cyml pins
curl -sSf https://raw.githubusercontent.com/MacCracken/cyrius/main/scripts/install.sh | CYRIUS_VERSION=6.7.24 sh

# Every suite
cyrius test
```

## Pull Request Process

1. **Fork and branch** — create a feature branch from `main`.
2. **Keep commits focused** — one logical change per commit.
3. **Write tests** — new features require tests; bug fixes require a regression
   test.
4. **Run CI locally** before pushing:
   ```bash
   cyrius distlib --all   # after a change in src/; its exit code 1 is expected (see cyrius.cyml)
   bash scripts/gates.sh  # what CI runs
   ```
   It uses Python 3 with libmpfr for the reference, qemu for aarch64 and wine for Windows, and says so where one is missing.
5. **Open a PR** against `main` with a clear description of the change.
6. **Address review feedback** — maintainers may request changes before merging.

## Code Style

- `cyrius fmt` and `cyrius lint` are clean, and every public function has a comment above it.
- Public names start with `muharrir_`, `Muharrir` or `MUHARRIR_`, internal ones with `_`.
- Use `#must_use` where the result is all that a function does.
- A function that allocates can fail: it returns a code and leaves its arguments as they were.
- A dependency that not every program needs goes into a bundle of its own.

## Accuracy

Every result is the exact one rounded once, on every target. That limit is never raised. An expected value comes from
mathematics or a cited source, never from a run of the library: see [ADR 0001](docs/adr/0001-cyrius-port.md) and
[getting started](docs/guides/getting-started.md#changing-a-function-that-computes). Expressions are abaco's: what is off there is
filed with abaco and repaired in it, not here.

## Testing Requirements

- All changes to public functions come with tests, in `tests/<module>.tcyr`.
- Benchmarks go in `tests/*.bcyr` and are run before and after performance-sensitive changes.
- Target: maintain or improve coverage on every PR.

```bash
cyrius test                        # the suites
CYRIUS_DCE=0 cyrius bench tests                 # the benchmarks
CYRIUS_DCE=0 cyrius fuzz --poison=ab tests      # the fuzzers
cyrius coverage --exec --min 80    # coverage
```

## Commit Messages

Use clear, imperative-mood commit messages:

```
add muharrir_selection_select_range for shift-click support

fix primary index drift after toggle removal
```

## License

By contributing, you agree that your contributions will be licensed under the
same license as the project (see [LICENSE](LICENSE)).
