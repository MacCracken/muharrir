#!/usr/bin/env bash
# muharrir — every check there is: the lock, the reference, the build and the bundles, the suites on three targets, then
# benches and fuzzing. CI runs this script whole.
#
#   bash scripts/gates.sh                 # everything; logs in build/gates/
#   bash scripts/gates.sh suites pe       # some parts. Parts may run at the same time, each in a shell of its own
#
# The parts: reference build hygiene suites aarch64 pe alone. `alone` has the benches, so nothing should run beside it.
#
# Rules, the sibling ports' (falak's gates.sh):
# - the lock is checked first: a build re-vendors lib/, so a later check would pass a lib/ a build had already repaired;
# - the gate verifies and never repairs: a stale golden file or bundle fails, and stays as it was;
# - each target's test log must equal ELF's, and every warning counts;
# - a step whose tooling is missing is SKIPped by name, never passed silently;
# - everything is written under build/; nothing is staged; no Rust is compiled or run.
set -u
cd "$(dirname "$0")/.." || exit 2
PARTS=("$@")
[ $# -gt 0 ] || PARTS=(reference build hygiene suites aarch64 pe alone)
OUT=build/gates
mkdir -p "$OUT"
export WINEDEBUG=-all
for v in $(compgen -e); do # the gate builds what the manifest says
    case $v in CYRIUS_HOME) ;; CYRIUS_*) unset "$v" ;; esac
done
ulimit -c 0 # a crash under qemu would leave a large core
PY="python3 -I -B"
FAILED=()
SKIPPED=()
STEPS=0
T0=$(date +%s)

fail() { # fail <what> [its log]
    FAILED+=("$1")
    echo "--- FAILED: $1"
    if [ -n "${2:-}" ] && [ -s "$2" ]; then tail -15 "$2" | sed 's/^/    | /'; fi
}
skip() { SKIPPED+=("$1"); echo "=== SKIP: $1"; }
run() { # run <name> <pattern that must appear> <cmd...> : a step, with its log, status and time
    local name=$1 pat=$2 log=$OUT/$1.out start rc
    shift 2
    STEPS=$((STEPS + 1))
    start=$(date +%s)
    "$@" > "$log" 2>&1
    rc=$?
    echo "=== $name: exit $rc, $(($(date +%s) - start)) s: $(grep -E "$pat" "$log" | tail -1)"
    if [ "$rc" -ne 0 ]; then
        fail "$name (exit $rc)" "$log"
    elif ! grep -qE "$pat" "$log"; then
        fail "$name (nothing matches /$pat/)" "$log"
    fi
    [ "$(grep -ci 'warning:' "$log")" -eq 0 ] || fail "$name (warnings)" "$log"
}
flags() { # flags <target> : sets `flag` for cyrius and `how` to run what it built
    case $1 in
        elf) flag=() how=() ;;
        bounds) flag=(--bounds) how=() ;;
        aarch64) flag=(--aarch64) how=(qemu-aarch64) ;;
        pe) flag=(--win) how=(wine) ;;
    esac
}
# What a program that evaluates expressions is built with. The dead-code elimination of Cyrius 6.7.20 to 6.7.24 refuses to
# write it for x86_64, "corrupted 1 live function body" (abaco's guide says so too, for a program with abaco alone).
EXPR=(env CYRIUS_DCE=0)
TARGETS=(elf)
for t in aarch64:qemu-aarch64 pe:wine; do
    if command -v "${t#*:}" > /dev/null; then TARGETS+=("${t%%:*}"); else skip "everything on ${t%%:*} (no ${t#*:} on this host)"; fi
done
# A Wine of the gate's own. In the shared ~/.wine another program's `wineserver -k` ends a suite halfway with exit code 0.
if [[ " ${TARGETS[*]} " == *" pe "* ]]; then
    export WINEPREFIX=$PWD/$OUT/wine
    (
        flock 9
        [ -f "$WINEPREFIX/system.reg" ] || { mkdir -p "$WINEPREFIX" && wineboot -i > /dev/null 2>&1; }
    ) 9> "$OUT/wine.lock"
fi
has() { [[ " ${TARGETS[*]} " == *" $1 "* ]]; }

# A test log less the compiler's notes, and less what only POSIX systems can be asked: how many checks there were.
told() { tr -d '\r' < "$1" | grep -E '^=== |FAIL'; }
suites() { # suites <name> <target> [flags...] : every suite, each with a summary of its own
    local name=$1 log=$OUT/$1.out all n
    flags "$2"
    shift 2
    all=$(find tests -name '*.tcyr' | wc -l)
    run "$name" "^$all passed, 0 failed" cyrius test "${flag[@]}" "$@" tests
    n=$(tr -d '\r' < "$log" | grep -cE '^[1-9][0-9]* passed, 0 failed \([1-9][0-9]* total\)$')
    [ "$n" -eq "$all" ] || fail "$name ($n of $all suites have a clean summary)" "$log"
    awk '/^[0-9]+ passed, [0-9]+ failed \([0-9]+ total\)/ { s += $1 } END { print "    " s " checks passed" }' "$log"
    if [ "$name" != test-elf ] && [ -s "$OUT/test-elf.out" ] && ! diff <(told "$OUT/test-elf.out") <(told "$log") > "$OUT/$name.diff"; then
        fail "$name (its groups are not ELF's)" "$OUT/$name.diff"
    fi
}

# The expressions on every target against scripts/oracle/expr_ref.py, which shares nothing with abaco: the tables of
# tests/golden, constants to 75 places, and random texts of every kind, others with another SEED. The values that the
# suites hold the library to come from the reference alone, never from a run.
part_reference() {
    local t x86="$OUT/eval-elf.lines" lines=()
    if ! $PY -c 'import ctypes, sys; ctypes.CDLL("libmpfr.so.6")' 2> /dev/null; then
        skip "the reference (no libmpfr.so.6 on this host)"
        return
    fi
    run golden 'up to date' $PY scripts/oracle/golden.py --check
    $PY scripts/oracle/golden.py --texts > "$OUT/texts"
    for t in "${TARGETS[@]}"; do
        flags "$t"
        run "eval-$t-build" 'OK \(' "${EXPR[@]}" cyrius build "${flag[@]}" scripts/oracle/eval_lines.cyr "$OUT/eval-$t"
        "${how[@]}" "$OUT/eval-$t" < "$OUT/texts" 2> /dev/null | tr -d '\r' > "$OUT/eval-$t.lines"
        cmp "$x86" "$OUT/eval-$t.lines" > /dev/null || fail "eval-$t (its lines are not ELF's)"
        lines+=("$OUT/eval-$t.lines")
    done
    run expressions ' 0 differ, [0-9]+ refused$' $PY scripts/oracle/golden.py --against "${lines[@]}"
    # Constants to 75 places, against the digits that the On-Line Encyclopedia of Integer Sequences has (A000796, A001113,
    # A002162, A002392, A002193, A049469, A049470): each line gives 0.
    [ "$("$OUT/eval-elf" < scripts/oracle/digits.txt | sort | uniq -c | tr -s ' ')" = " 9 0000000000000000" ] || fail "expressions (a constant's digits)"
    run random-expressions ' 0 differ' $PY scripts/oracle/expr_check.py --n 14000 --seed "${SEED:-1}" "$OUT/eval-elf"
}

# The bundles, included alone as a program does, with the events and without; and the examples, on every target.
part_build() {
    local t d e b
    run build 'OK \(' cyrius build src/main.cyr build/muharrir
    run distlib-check '^ +4 bundle\(s\) checked' cyrius distlib --check
    for b in muharrir muharrir-expr muharrir-history muharrir-hw; do
        grep -q "current: dist/$b.cyr" "$OUT/distlib-check.out" || fail "dist/$b.cyr is not current" "$OUT/distlib-check.out"
    done
    # A bridge's undefined names are the core's and its library's, and its example is built below without a warning.
    if sed '/current: dist\/muharrir\.cyr/q' "$OUT/distlib-check.out" | grep -q 'undefined'; then
        fail "dist/muharrir.cyr uses a name nothing defines" "$OUT/distlib-check.out"
    fi
    cat > "$OUT/consumer.cyr" << 'END'
include "dist/muharrir.cyr"

fn main(): i64 {
    alloc_init();
    var d: MuharrirDirtyState;
    muharrir_dirty_init(&d);
    muharrir_dirty_mark(&d);
    if (muharrir_dirty_is_dirty(&d) == 1) { println("muharrir bundle ready"); }
    return 0;
}
var r = main();
sys_exit_group(r);
END
    # The README's program is one that a reader can build.
    sed -n '/^```cyrius$/,/^```$/p' README.md | grep -v '^```' > "$OUT/readme.cyr"
    run readme-build 'OK \(' "${EXPR[@]}" cyrius build "$OUT/readme.cyr" "$OUT/readme"
    run readme '^\(1, 2, 3\)$' "$OUT/readme"
    for t in "${TARGETS[@]}"; do
        flags "$t"
        for d in plain logging; do
            [ $d = plain ] && define=() || define=(-D MUHARRIR_LOGGING)
            run "consumer-$t-$d-build" 'OK \(' cyrius build "${flag[@]}" "${define[@]}" "$OUT/consumer.cyr" "$OUT/consumer-$t-$d"
            run "consumer-$t-$d" '^muharrir bundle ready' "${how[@]}" "$OUT/consumer-$t-$d"
        done
        for e in docs/examples/*.expected; do
            e=$(basename "$e" .expected)
            run "example-$e-$t-build" 'OK \(' "${EXPR[@]}" cyrius build "${flag[@]}" "docs/examples/$e.cyr" "$OUT/$e-$t"
            run "example-$e-$t" '.' "${how[@]}" "$OUT/$e-$t"
            # Two lines of basic.cyr say what the machine has.
            if ! diff <(tr -d '\r' < "$OUT/example-$e-$t.out" | grep -v '^Hardware: \|^  GPU memory: ') "docs/examples/$e.expected" \
                > "$OUT/example-$e-$t.diff"; then
                fail "example-$e-$t (its output is not docs/examples/$e.expected)" "$OUT/example-$e-$t.diff"
            fi
        done
    done
}

# Every Cyrius file formatted and lint-clean, every public function documented, and no include that leads outside.
part_hygiene() {
    local f n=0 bad=0
    while read -r f; do
        n=$((n + 1))
        cyrius fmt --check "$f" > /dev/null 2>&1 || { fail "fmt $f"; bad=1; }
        if cyrius lint "$f" 2>&1 | grep -E '^ +(warn|deferral) line|^error' > "$OUT/lint.out"; then fail "lint $f" "$OUT/lint.out"; fi
    done < <(find src tests docs/examples scripts -name '*.*cyr' -type f | LC_ALL=C sort)
    for f in src/*.cyr; do
        if cyrius doc --check "$f" 2>&1 | grep -E 'undocumented: ' > "$OUT/doc.out"; then fail "doc $f" "$OUT/doc.out"; fi
    done
    cyrius vet src/main.cyr > /dev/null 2>&1 || fail "vet src/main.cyr"
    for f in dist/*.cyr; do cyrius vet "$f" > /dev/null 2>&1 || fail "vet $f"; done
    [ "$n" -gt 20 ] || fail "hygiene ($n files)"
    echo "=== hygiene: $n files"
    run doc-links ' 0 broken, .* 0 unknown$' $PY scripts/doc_links.py
}

part_suites() {
    suites test-elf elf
    suites test-bounds bounds
    suites test-logging elf -D MUHARRIR_LOGGING
    run coverage 'gate OK' cyrius coverage --exec --min 80
}
part_aarch64() { if has aarch64; then suites test-aarch64 aarch64; fi; }
part_pe() { if has pe; then suites test-pe pe; fi; }
part_alone() {
    run bench '^=== [1-9][0-9]* passed, 0 failed ===$' "${EXPR[@]}" cyrius bench tests
    run fuzz '^=== [1-9][0-9]* passed, 0 failed ===$' "${EXPR[@]}" cyrius fuzz --poison=ab --bounds tests
}

lib_digest() { { find lib -type f | LC_ALL=C sort; echo cyrius.lock; } | xargs sha256sum | sha256sum; }
echo "=== muharrir gates at $(git rev-parse --short HEAD 2> /dev/null): $(cyrius version 2>&1 | head -1); ${PARTS[*]}"
LIB0=$(lib_digest)
run "deps-locked-${PARTS[0]}" '.' cyrius deps --locked --features expr,history,hw
if [ "${#FAILED[@]}" -gt 0 ]; then
    echo "=== stopped: lib/ or cyrius.lock is not what the pin resolves, and a build would write over it"
    exit 1
fi
for part in "${PARTS[@]}"; do
    case $part in
        reference | build | hygiene | suites | aarch64 | pe | alone) "part_$part" ;;
        *) echo "gates.sh: no part is called $part"; exit 2 ;;
    esac
done
[ "$LIB0" = "$(lib_digest)" ] || fail "lib/ or cyrius.lock changed during the run"

echo "=== $STEPS steps in $(($(date +%s) - T0)) s"
[ "${#SKIPPED[@]}" -eq 0 ] || printf '=== SKIPPED: %s\n' "${SKIPPED[@]}"
if [ "${#FAILED[@]}" -gt 0 ]; then
    printf '=== FAILED: %s\n' "${FAILED[@]}"
    exit 1
fi
echo "=== every gate passed: ${PARTS[*]}"
