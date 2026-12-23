"""Lists the expressions of tests/golden that muharrir does not get right yet, on the abaco it depends on.

    python3 -I -B scripts/oracle/open_rows.py --texts                              # what to feed eval_lines
    python3 -I -B scripts/oracle/open_rows.py [--check] <x86_64 lines> [<aarch64 lines>]

tests/golden/expr.txt and conflicts.txt say what is right: the exact value rounded once, or that there is none. A row
misses when another f64 comes out, when a value comes out where there is none, or none where there is one. Those rows go
to tests/golden/expr-open.txt: the text, what x86_64 gives and what aarch64 gives, "=" for the right value. This file is
a record, never a source of expected values: tests/expr.tcyr holds every other row to the bit.

--check changes nothing and exits 1 when the file is not what these lines give: a row that misses and is not listed, one
that is listed and is right by now, or other bits than before. Without aarch64's lines its column is not looked at.
"""
import argparse
import collections
import pathlib
import re
import sys

GOLDEN = pathlib.Path(__file__).resolve().parent.parent.parent / "tests" / "golden"
OPEN = GOLDEN / "expr-open.txt"


def right():
    """Every text of the two tables with its accurate line, once."""
    rows = {}
    for name in ("expr.txt", "conflicts.txt"):
        for line in (GOLDEN / name).read_text().splitlines():
            fields = line.split("\t")
            rows.setdefault(fields[0], fields[-1])
    return rows


def is_value(line):
    return re.fullmatch("[0-9a-f]{16}", line) is not None


def order(line):
    i = int(line, 16)
    return i if i < 1 << 63 else (1 << 63) - i


def miss(got, want):
    """None when `got` is right, or what kind of miss it is."""
    if not is_value(want):
        return "a value where there is none" if is_value(got) else None
    if not is_value(got):
        return "no value where there is one"
    d = abs(order(got) - order(want))
    return None if got == want else "1 ulp" if d <= 1 else "2 to 4 ulp" if d < 5 else "5 to 1000 ulp" if d <= 1000 else "more"


def lines(name, n):
    got = pathlib.Path(name).read_bytes().decode().replace("\r\n", "\n").split("\n")[:-1]
    if len(got) != n:
        sys.exit("open_rows: %s has %d lines for %d texts" % (name, len(got), n))
    return got


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--texts", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("lines", nargs="*")
    a = p.parse_args()
    rows = right()
    if a.texts:
        sys.stdout.buffer.write("".join(t + "\n" for t in rows).encode())
        return 0
    columns = [lines(name, len(rows)) for name in a.lines]
    now, kinds = {}, collections.Counter()
    for (text, want), *got in zip(rows.items(), *columns):
        kind = [miss(g, want) for g in got]
        if any(kind):
            now[text] = [g if k else "=" for g, k in zip(got, kind)]
            kinds[next(k for k in kind if k)] += 1
    old = {}
    if OPEN.exists():
        for line in OPEN.read_text().splitlines():
            text, *was = line.split("\t")
            old[text] = was
    if len(columns) == 1:                                     # aarch64's column is taken as it is
        old = {t: was[:1] for t, was in old.items() if was[0] != "="}
    new = [t for t in now if t not in old]
    gone = [t for t in old if t not in now]
    other = [t for t in now if t in old and now[t] != old[t]]
    for what, texts in (("misses and is not listed", new), ("is listed and right", gone), ("gives other bits", other)):
        for t in texts[:10]:
            print("%s: %s  %s, accurate %s" % (what, t, now.get(t, ""), rows.get(t, "no longer a row")))
    if not a.check and len(columns) == 2:
        OPEN.write_text("".join("\t".join([t] + got) + "\n" for t, got in now.items()))
    print("open_rows: %d of %d miss (%s), %d new, %d right by now, %d changed" % (len(now), len(rows),
          ", ".join("%s: %d" % (k, kinds[k]) for k in ("1 ulp", "2 to 4 ulp", "5 to 1000 ulp", "more",
          "a value where there is none", "no value where there is one")), len(new), len(gone), len(other)))
    return a.check and bool(new or gone or other)


if __name__ == "__main__":
    sys.exit(main())
