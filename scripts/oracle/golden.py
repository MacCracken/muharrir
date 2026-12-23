"""Writes the expressions that tests/expr.tcyr holds the evaluator to, from scripts/oracle/expr_ref.py and nothing else.

    python3 -I -B scripts/oracle/golden.py [--check]

- tests/golden/expr.txt: a text, a tab, and its line: 16 hex digits, or "!<code> <text>".
- tests/golden/conflicts.txt: a text, what the Rust crate 0.24.0 gives for it, and the accurate line. The Rust column was
  measured once (rustc 1.100.1 on x86_64 Linux, whose sin and exp are glibc's) and is kept as it is; the third column is
  computed here.

- docs/adr/0003-divergences.md: the same conflicts as a table, between its two markers, with what muharrir gives now, which
  tests/golden/expr-open.txt records (open_rows.py).

--check changes nothing and exits 1 when a file is not what this would write.
"""
import argparse
import pathlib
import random
import re
import struct
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import expr_check  # noqa: E402
import expr_ref  # noqa: E402

GOLDEN = HERE.parent.parent / "tests" / "golden"
# Differences that are tiny and real: a sign, floor or round must see them. And zeros that only an identity shows, beside
# a number whose own radius must not count as one that was met.
CLOSE = """
max(1,e)-floor(sin(pi))
max(e,1)+sign(sqrt(2)^2-2)
min(pi,4)-isprime(sin(pi))
max(e,e)-floor(sin(pi))
median(9, 4, 931.3030218560365+2, 7*e)-isprime(sin(PI) * -1e3)*6
median(e,1)-floor(sin(pi))
median(e,-e)
median(sqrt(2),-sqrt(2),pi,-pi)-floor(sin(pi))
stddev(1,e)-floor(sin(pi))
83-1e-320^1e308%3
trunc(1e-320^1e308)
fract(0.5+1e-320^1e308)
trunc(tanh(400))
trunc(-tanh(400))
trunc(cosh(1e-330))
trunc(sqrt(2)^2/2)
trunc(-(sqrt(2)^2)/2)
sign(1-tanh(300))
sign(1-tanh(400))
sign(1-tanh(700))
sign(1-tanh(800))
floor(tanh(400))
floor(tanh(700))
ceil(tanh(400))-1
sign(cos(1e-170)-1)
floor(cos(1e-170))
floor(cos(1e-300))
sign(pi/2-atan(1e335))
sign(pi/2-atan(1e500))
sign(pi/2-atan(1e640))
floor(2*atan(1e400)/pi)
floor(2*atan(1e650)/pi)
sign(exp(1e-400)-1)
sign(exp(1e-700)-1)
sign(exp(-900)*1)
floor(1-exp(-900))
floor(1-exp(-1500))
floor(1-exp(-1600))
sign(sqrt(1+1e-400)-1)
floor(sqrt(1-1e-600))
floor(cosh(1e-330))
ceil(cosh(1e-330))
sign(ln(1+1e-500))
sign(log10(1+1e-640))
gcd(2+exp(-800),4)
1%tanh(400)
sign(acosh(1+1e-660))
sign((1-tanh(400))^2)
sign((1-tanh(700))^2)
sign((1-tanh(300))^4)
floor(1-(1-tanh(300))^4)
round(0.5-exp(-1000))
round(0.5-exp(-1540))
floor(1-2^-1100)
floor(1-2^-2100)
floor(1-2^-3000)
floor(1-2^-0.5^-11)
sign(2^(1/3)-2^(1/3+1e-400))
floor(tanh(400)^0.5)
floor(sin(pi/2-1e-200))
floor(sin(pi/2-1e-330))
floor(sin(pi/2+1e-331))
""".split("\n")[1:-1]
# What people type into a field, besides what conflicts.txt has.
EVERYDAY = """
1/3
2/3
100/3
1920/1080
1080*16/9
19.99*3
4.99+5.99
99.99-0.01
1.1+2.2
1.1*1.1
0.7+0.1
0.5+0.25
100*1.15
50*15%
200+15%
3.3/3
1-0.9
0.3-0.1
24/1.001
30000/1001
60*60*24
2^10
2^0.5
10^-3
1.05^10
sqrt(2)
sqrt(2)/2
sqrt(3)/2
sqrt(3^2+4^2)
sqrt(1920^2+1080^2)
pi/2
pi/180
2*pi
2*pi*50
45*pi/180
sin(pi/2)
cos(pi/3)
cos(pi)
tan(pi/4)
sin(30*pi/180)
sin(rad(30))
deg(pi)
deg(pi/3)
rad(90)
rad(180)
atan2(1,1)
atan(1)*4
exp(1)
ln(2)
log(1000)
log10(2)
log2(8)
round(2.5)
floor(7/2)
-7%3
7%3
min(3,1.5)
max(0.1,0.2)
abs(-3.5)
(1+2)*2.5
mean(1,2,3,4)
""".split("\n")[1:-1]
EACH = {"sweep": 700, "random": 700, "hard": 500, "broken": 300}


def texts():
    seen = set(CLOSE + EVERYDAY)
    yield from CLOSE
    yield from EVERYDAY
    for kind, n in EACH.items():
        for t in expr_check.MADE[kind](random.Random("golden " + kind), n):
            if t not in seen and "\t" not in t:
                seen.add(t)
                yield t


def shown(line):
    """A line's value as Python and Rust write it, or the error's text."""
    if re.fullmatch("[0-9a-f]{16}", line):
        x = struct.unpack(">d", bytes.fromhex(line))[0]
        return repr(x).removesuffix(".0").replace("e+", "e")
    return "error: " + line.split(" ", 1)[1].removeprefix("eval error: ").removeprefix("Math error: ")


def table(rows):
    """The conflicts with three values: 0.24.0's, the accurate one, and what muharrir gives now (expr-open.txt)."""
    now = {line.split("\t")[0]: line.split("\t")[1:] for line in (GOLDEN / "expr-open.txt").read_text().splitlines()}
    out = ["| Expression | 0.24.0 | Accurate | muharrir on abaco 2.8.0 |\n|---|---|---|---|\n"]
    for t, rust, _ in rows:
        right = shown(expr_ref.value(t))
        got = [right if g == "=" else shown(g) for g in now.get(t, ["="])]
        out.append("| `%s` | %s | %s | %s |\n" % (t.replace("|", "\\|"), shown(rust), right,
                   "accurate" if set(got) == {right} else got[0] if len(set(got)) == 1 else "%s, on aarch64 %s" % tuple(got)))
    return "".join(out)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    lines = [(t, expr_ref.value(t)) for t in texts()]
    conflicts = GOLDEN / "conflicts.txt"
    rows = [line.split("\t") for line in conflicts.read_text().splitlines()]
    want = {
        GOLDEN / "expr.txt": "".join("%s\t%s\n" % x for x in lines if x[1] is not None),
        conflicts: "".join("%s\t%s\t%s\n" % (t, rust, expr_ref.value(t)) for t, rust, _ in rows),
    }
    register = GOLDEN.parent.parent / "docs" / "adr" / "0003-divergences.md"
    before, _, rest = register.read_text().partition("<!-- conflicts -->\n")
    want[register] = before + "<!-- conflicts -->\n" + table(rows) + "<!-- /conflicts -->" + rest.partition("<!-- /conflicts -->")[2]
    stale = [f for f, text in want.items() if not f.exists() or f.read_text() != text]
    if not a.check:
        for f in stale:
            f.write_text(want[f])
    print("golden: %d expressions, %d conflicts, %s" % (want[GOLDEN / "expr.txt"].count("\n"), len(rows),
          ", ".join(f.name + (" is stale" if a.check else " written") for f in stale) or "up to date"))
    return a.check and bool(stale)


if __name__ == "__main__":
    sys.exit(main())
