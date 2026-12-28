"""Writes the expressions that tests/expr.tcyr holds the evaluator to, from scripts/oracle/expr_ref.py and nothing else.

    python3 -I -B scripts/oracle/golden.py [--check]
    python3 -I -B scripts/oracle/golden.py --texts                    # what to feed eval_lines
    python3 -I -B scripts/oracle/golden.py --against <lines> ...      # what eval_lines gave, a file for each target

- tests/golden/expr.txt: a text, a tab, and its line: 16 hex digits, or "!<code> <text>".
- tests/golden/conflicts.txt: a text, what the Rust crate 0.24.0 gives for it, and the accurate line. The Rust column was
  measured once (rustc 1.100.1 on x86_64 Linux, whose sin and exp are glibc's) and is kept as it is; the third column is
  computed here.

- docs/adr/0003-divergences.md: the same conflicts as a table, between its two markers.

--check changes nothing and exits 1 when a file is not what this would write. --against exits 1 when a value differs, or when
more texts than expr_check.SELDOM allows are refused as undecided. An error counts as one whatever its code and text.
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
0xFF
0xff*2
0b1010
1_920*1_080
cbrt(27)
hypot(1920,1080)
mod(-90,360)
-90%360
clamp(1.2,0,1)
lerp(0,255,0.3)
lerp(10,20,1/3)
log(8,2)
gamma(5)
0.5!
erf(0.5)
min(3,1,2)
max(0.1,0.2,0.3)
binomial(52,5)
choose(49,6)
nextprime(1000)
totient(36)
gcd(1920,1080)
gcd(1920,1080,720)
lcm(24,30)
1920/gcd(1920,1080)
if(1920/1080 > 1.5, 16/9, 4/3)
0.1+0.2 == 0.3
0.1+0.2 != 0.3
sqrt(2)^2 == 2
sqrt(2)^2 < 2
1 < 2 && 2 < 3
1 < 2 < 3
not 0
not 1 == 2
0 || 0.5
if(0, 1/0, 7)
0 && 1/0
1 || foo
0xF0 & 0x3C
0xF0 | 0x0F
xor(0xF0,0xFF)
1 << 10
-41 >> 3
1/ln(0)
fract(-1.25)
50%(20)
""".split("\n")[1:-1]
# Where a function's integers end.
EDGES = """
nextprime(9223372036854775782)
nextprime(9223372036854775783)
nextprime(1e20)
prevprime(9223372036854775807)
prevprime(3)
prevprime(2)
totient(9223372036854775783)
totient(9223372036854775807)
totient(0)
totient(-1)
binomial(1e18,5e17)
binomial(1e18,1)
binomial(62,31)
binomial(66,33)
binomial(67,33)
binomial(4294967296,2)
binomial(5,6)
binomial(-1,1)
choose(1e18,5e17)
perm(20,20)
perm(21,20)
fib(92)
fib(93)
sigma(9223372036854775807)
numdiv(9200527969062830400)
isqrt(9223372036854775807)
gcd(-9223372036854775807,49)
lcm(9223372036854775807,2)
modinv(3,9223372036854775807)
modpow(3,-1,9223372036854775807)
modpow(2,9223372036854775807,1)
jacobi(2,1)
1<<62
1<<63
9007199254740991|0
9007199254740992|0
0x20000000000000
0x20000000000001
factorial(170)
factorial(171)
factorial(170.6)
factorial(170.7)
(-1)!
(-0.5)!
""".split("\n")[1:-1]
EACH = {"sweep": 700, "random": 700, "hard": 500, "integers": 400, "logic": 400, "broken": 300}


def texts():
    seen = set(CLOSE + EVERYDAY + EDGES)
    yield from CLOSE
    yield from EVERYDAY
    yield from EDGES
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
    """The conflicts with both values: 0.24.0's and the accurate one."""
    out = ["| Expression | 0.24.0 | Accurate |\n|---|---|---|\n"]
    for t, rust, right in rows:
        out.append("| `%s` | %s | %s |\n" % (t.replace("|", "\\|"), shown(rust), shown(right)))
    return "".join(out)


def golden():
    """Every text of the two tables with its accurate line, once."""
    rows = {}
    for name in ("expr.txt", "conflicts.txt"):
        for line in (GOLDEN / name).read_text().splitlines():
            fields = line.split("\t")
            rows.setdefault(fields[0], fields[-1])
    return rows


def against(name, rows):
    """Compares what an eval_lines gave for the texts of the tables with the tables. Returns how many differ and how many the
    library refused to decide."""
    got = pathlib.Path(name).read_bytes().decode().replace("\r\n", "\n").split("\n")[:-1]
    if len(got) != len(rows):
        sys.exit("golden: %s has %d lines for %d texts" % (name, len(got), len(rows)))
    kinds = [expr_check.verdict(g, w) for g, w in zip(got, rows.values())]
    for (t, w), g, kind in zip(rows.items(), got, kinds):
        if kind:
            print("%s  %s\n   got  %s\n   want %s" % (kind, t, g, w))
    return kinds.count(expr_check.DIFFERS), kinds.count(expr_check.REFUSED)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    p.add_argument("--texts", action="store_true")
    p.add_argument("--against", nargs="+", default=[])
    a = p.parse_args()
    if a.texts:
        sys.stdout.buffer.write("".join(t + "\n" for t in golden()).encode())
        return 0
    if a.against:
        rows = golden()
        counts = [against(name, rows) for name in a.against]
        differ, refused = (sum(c) for c in zip(*counts))
        print("golden: %d texts on %d targets, %d differ, %d refused" % (len(rows), len(counts), differ, refused))
        return differ > 0 or refused * expr_check.SELDOM > len(rows) * len(counts)
    lines = [(t, expr_ref.value(t)) for t in texts()]
    conflicts = GOLDEN / "conflicts.txt"
    rows = [line.split("\t") for line in conflicts.read_text().splitlines()]
    rows = [(t, rust, expr_ref.value(t)) for t, rust, _ in rows]
    want = {
        GOLDEN / "expr.txt": "".join("%s\t%s\n" % x for x in lines if x[1] is not None),
        conflicts: "".join("%s\t%s\t%s\n" % row for row in rows),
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
