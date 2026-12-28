#!/usr/bin/env bash
set -euo pipefail

# Runs the benchmarks, appends the results to a CSV history, and writes benchmarks.md with three points: the first run,
# the previous one and this one.
#
# Usage:
#   ./scripts/bench-history.sh              # bench-history.csv
#   ./scripts/bench-history.sh results.csv  # another history
#
# The time recorded is the fastest of a benchmark's runs, which other programs on the machine disturb least.

cd "$(dirname "$0")/.."
HISTORY="${1:-bench-history.csv}"
OUT=benchmarks.md
NOW=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
COMMIT=$(git rev-parse --short HEAD 2> /dev/null || echo unknown)
# CYRIUS_DCE=0: see EXPR in scripts/gates.sh.
[ -z "$(git status --porcelain -- src tests cyrius.cyml 2> /dev/null)" ] || COMMIT="$COMMIT+"      # + for changes on top
BRANCH=$(git branch --show-current 2> /dev/null || echo unknown)

LOG=$(CYRIUS_DCE=0 cyrius bench tests 2>&1) || { echo "$LOG"; echo "the benchmarks failed: nothing recorded" >&2; exit 1; }
echo "$LOG" | grep -E '^  \w+: .* avg \(min=' || { echo "no benchmark in the output: nothing recorded" >&2; exit 1; }

[ -f "$HISTORY" ] || echo "timestamp,commit,branch,benchmark,estimate_ns" > "$HISTORY"
echo "$LOG" | sed -nE 's/^  (\w+): .* avg \(min=([0-9.]+)(ns|us|ms|s) .*/\1 \2 \3/p' |
    awk -v head="$NOW,$COMMIT,$BRANCH" 'BEGIN { u["ns"] = 1; u["us"] = 1e3; u["ms"] = 1e6; u["s"] = 1e9 }
        { printf "%s,%s,%.3f\n", head, $1, $2 * u[$3] }' >> "$HISTORY"

awk -F, '
    function show(ns) {
        if (ns == "") return "—"
        if (ns < 1e3) return sprintf("%.0f ns", ns)
        if (ns < 1e6) return sprintf("%.2f µs", ns / 1e3)
        return sprintf("%.2f ms", ns / 1e6)
    }
    NR == 1 { next }
    !($1 in seen) { seen[$1] = 1; run[++runs] = $1; commit[$1] = $2 }
    { t[$1, $4] = $5; if (!($4 in known)) { known[$4] = 1; name[++names] = $4 } }
    END {
        print "# Benchmarks\n\nThe fastest run of each benchmark. Written by `scripts/bench-history.sh`.\n"
        a = run[1]; b = runs > 2 ? run[runs - 1] : ""; c = run[runs]
        print "| Point | Date | Commit |\n|---|---|---|"
        print "| First | " a " | `" commit[a] "` |"
        if (b != "") print "| Previous | " b " | `" commit[b] "` |"
        print "| Latest | " c " | `" commit[c] "` |\n"
        print "| Benchmark | First | Previous | Latest |\n|---|---|---|---|"
        for (i = 1; i <= names; i++) {
            n = name[i]
            print "| `" n "` | " show(t[a, n]) " | " (b == "" ? "—" : show(t[b, n])) " | " show(t[c, n]) " |"
        }
        printf "\n%d benchmarks, %d runs in the history.\n", names, runs
    }' "$HISTORY" > "$OUT"
tail -1 "$OUT"
echo "written: $HISTORY, $OUT"
