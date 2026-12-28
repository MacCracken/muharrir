"""Holds muharrir's evaluator to scripts/oracle/expr_ref.py: every bit of a value, and that there is none where there is none.

    python3 -I -B scripts/oracle/expr_check.py [--n 20000] [--seed 1] [--only sweep,random,hard,integers,logic,equal,broken]
        <command ...>

<command> is a build of scripts/oracle/eval_lines.cyr: `build/eval_lines`, `qemu-aarch64 build/eval_lines-aarch64` or
`wine build/eval_lines.exe`. The texts are
- sweep: each function at random f64s of every size, and next to the places where it is hard;
- random: expressions made by the grammar;
- hard: values close to the middle of two f64s, and equalities that only exact arithmetic sees;
- integers: the functions of integers, up to where they end;
- logic: comparisons, conditions and the operators of bits;
- equal: an expression beside a zero that only an identity shows, which must not disturb it;
- broken: texts cut, swapped and spoilt.
Exits 1 on any difference, and when more than one text in SELDOM is refused as undecided (each is printed). A line the
reference cannot say is counted, never passed silently.
"""
import argparse
import concurrent.futures
import os
import pathlib
import random
import resource
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import expr_ref  # noqa: E402

REFUSED, DIFFERS = "refused", "DIFFERS"
SELDOM = 500                                             # one text in so many may be refused, of texts made to be hard
ONE = [f for f in expr_ref.SIMPLE if f not in ("gamma", "lgamma", "erf", "erfc")]
SMOOTH = "sqrt sin cos tan log log10 ln log2 exp asin acos atan sinh cosh tanh asinh acosh atanh deg rad abs fract cbrt".split()
SLOW = "gamma lgamma erf erfc factorial".split()         # up to a tenth of a second each in the reference


def verdict(got, want):
    """What is wrong with the line `got`, or None. The reference's None is no answer, and nothing is wrong."""
    if want is None or got == want or got[:1] == want[:1] == "!":
        return None
    return REFUSED if got.startswith("!19 ") else DIFFERS


def f64(r, lo=-1074, hi=1023):
    """A random f64 with an exponent from lo to hi, as its shortest text."""
    e = r.randint(lo, hi)
    x = (1 + r.getrandbits(52) / 2 ** 52) * 2.0 ** max(e, -1022) * (2.0 ** (e + 1022) if e < -1022 else 1)
    return repr(x)


def sweep(r, n):
    ranges = {"exp": (-60, 9), "sinh": (-60, 9), "cosh": (-30, 9), "tanh": (-60, 6), "asin": (-60, -1), "acos": (-60, -1),
              "atanh": (-60, -1), "acosh": (0, 1023)}
    for _ in range(n):
        if r.random() < 0.04:
            f = r.choice(SLOW)
            yield "%s(%s%s)" % (f, r.choice(["", "", "-"]), f64(r, -20, {"erf": 2, "erfc": 4}.get(f, 7)))
            continue
        f = r.choice(SMOOTH)
        lo, hi = ranges.get(f, (-1074, 1023))
        if r.random() < 0.5:
            lo, hi = max(lo, -12), min(hi, 12)
        x = f64(r, lo, hi)
        if f in ("sin", "cos", "tan", "exp", "asin", "atan", "sinh", "tanh", "asinh", "atanh", "deg", "rad", "abs", "fract") and r.random() < 0.5:
            x = "-" + x
        if f in ("ln", "log", "log2", "log10", "acosh") and r.random() < 0.3:
            x = "1+" + f64(r, -60, -1)                   # near a zero of the logarithm
        elif f in ("asin", "acos", "atanh") and r.random() < 0.3:
            x = "1-" + f64(r, -60, -1)
        elif f in ("sin", "cos", "tan") and r.random() < 0.3:
            x = "%d*pi/2+%s" % (r.randint(-10 ** 6, 10 ** 6), f64(r, -60, -1))
        yield "%s(%s)" % (f, x)


def number(r):
    k = r.random()
    if k < 0.45:
        return str(r.randint(0, 12))
    if k < 0.6:
        return r.choice(["0.1", "0.2", "0.3", "0.5", "1.5", "2.5", ".5", "7.", "100", "1e3", "1E-3", "1e+2", "0.25", "3.75", "1e16", "1e308", "1e-320", "180"])
    if k < 0.75:
        return "%.*f" % (r.randint(1, 6), r.uniform(0, 100))
    if k < 0.85:
        return r.choice(["pi", "e", "tau", "PI", "TAU", "E"])
    return f64(r, -20, 20) if k < 0.97 else f64(r)


def expression(r, depth):
    k = r.random()
    if depth <= 0 or k < 0.2:
        return number(r)
    if k < 0.55:
        op = r.choice(["+", "-", "*", "/", "+", "-", "*", "/", "%", " + ", " * ", "^"])
        b = str(r.randint(-4, 6)) if op == "^" and r.random() < 0.7 else expression(r, depth - 1)
        return expression(r, depth - 1) + op + b
    if k < 0.68:
        return "(" + expression(r, depth - 1) + ")"
    if k < 0.73:
        return "-" + expression(r, depth - 1)
    if k < 0.76:
        return expression(r, depth - 1) + "%"
    if k < 0.77:
        return str(r.randint(0, 25)) + "!"
    if k < 0.93:
        return r.choice(ONE) + "(" + expression(r, depth - 1) + ")"
    if k < 0.96:
        return r.choice(list(expr_ref.PAIRS)) + "(" + expression(r, depth - 1) + "," + expression(r, depth - 1) + ")"
    if k < 0.97:
        return r.choice(["clamp", "lerp", "if"]) + "(" + ",".join(expression(r, depth - 1) for _ in range(3)) + ")"
    if k < 0.98:
        return r.choice(list(expr_ref.SOME)) + "(" + ", ".join(expression(r, depth - 2) for _ in range(r.randint(2, 5))) + ")"
    return r.choice(list(expr_ref.MANY)) + "(" + ", ".join(expression(r, depth - 2) for _ in range(r.randint(1, 5))) + ")"


def randoms(r, n):
    for _ in range(n):
        yield expression(r, r.randint(1, 5))[:1024]


def hard(r, n):
    for _ in range(n):
        k = r.randint(0, 9)
        a, b = r.randint(1, 40), r.randint(1, 40)
        if k == 0:                                       # a tie, and a hair to either side of one
            m = r.getrandbits(52) | 1 << 52
            e = r.randint(-900, 900)
            yield "(%d*2+1)*2^%d%s" % (m, e, r.choice(["", "+2^%d" % (e - r.randint(1, 1000)), "-2^%d" % (e - r.randint(1, 1000))]))
        elif k == 1:                                     # the same among subnormals
            yield "(%d*2+1)*2^-1075%s" % (r.getrandbits(r.randint(1, 51)), r.choice(["", "+1e-340", "-1e-340"]))
        elif k == 2:
            yield "sqrt(%d)*sqrt(%d)-sqrt(%d)" % (a, b, a * b)
        elif k == 3:
            yield "floor(ln(%d)/ln(%d)+ln(%d)/ln(%d))" % (a, a + 1, a, a + 1)
        elif k == 4:
            yield "%s(sqrt(%d)^2)" % (r.choice(["floor", "ceil", "round", "trunc", "fract", "isprime", "factorial", "fib"]), a)
        elif k == 5:
            yield "%s(%d*%s/%d)" % (r.choice(["sin", "cos", "tan"]), a, r.choice(["pi", "tau", "4*atan(1)"]), r.choice([1, 2, 3, 4, 6]))
        elif k == 6:
            yield "exp(ln(%d))%s%d" % (a, r.choice(["-", "/", "%", "+"]), b)
        elif k == 7:
            yield "(%d^(1/%d))^%d%s%d" % (a, b, b, r.choice(["-", "/", "%"]), a)
        elif k == 8:
            yield "%s(%d.%d, %d/%d)" % (r.choice(["min", "max", "atan2", "median", "stddev"]), a, b, b, a)
        else:
            yield "%d.%d %% 0.%d" % (r.randint(0, 999), r.randint(0, 99), a)


def integer(r):
    """An integer up to and a little past 2^63, small ones more often."""
    k = r.random()
    if k < 0.9:
        return str(r.getrandbits(r.choice([3, 6, 10, 20, 40, 53, 62, 63])))
    return str(r.choice([2 ** 53, 2 ** 62, 2 ** 63]) + r.randint(-3, 3))


def integers(r, n):
    """Exact integer functions, less a number near the result where it is past 2^53, so that its last digits show."""
    for _ in range(n):
        f = r.choice("nextprime prevprime totient sigma numdiv mobius carmichael isqrt isprime binomial choose perm jacobi modinv "
                     "modpow gcd lcm xor fib factorial mod".split())
        a = [integer(r) for _ in range({"modpow": 3, "gcd": r.randint(2, 4), "lcm": r.randint(2, 4)}.get(f, 2 if f in expr_ref.PAIRS else 1))]
        if f in ("binomial", "choose", "perm", "fib", "factorial") and r.random() < 0.8:
            a = [str(r.randint(0, 100)) for _ in a]
        if f in ("nextprime", "prevprime") and r.random() < 0.8:
            a = [str(r.randint(0, 2 ** r.randint(3, 62)))]
        if r.random() < 0.1:
            a[0] = r.choice(["-" + a[0], a[0] + ".5", "sqrt(%s)^2" % a[0]])
        t = "%s(%s)" % (f, ", ".join(a))
        yield t + r.choice(["", "", "%1000003", "-" + a[0]])


def condition(r, depth):
    k = r.random()
    if depth <= 0 or k < 0.5:
        a = expression(r, 1)
        b = r.choice([a, "(%s)" % a, expression(r, 1), "sqrt((%s)^2)" % a, "(%s)+1e-300" % a])
        return a + r.choice([" < ", "<=", " > ", ">=", " == ", " != "]) + b
    if k < 0.75:
        return condition(r, depth - 1) + r.choice([" && ", "||"]) + condition(r, depth - 1)
    if k < 0.85:
        return "not " + condition(r, depth - 1)
    return "(" + condition(r, depth - 1) + ")"


def based(r):
    k = r.getrandbits(r.choice([4, 8, 16, 32, 53]))
    return r.choice(["%d", "0x%x", "0X%X", "0o%o"]) % k if r.random() < 0.8 else "0b" + bin(k)[2:]


def logic(r, n):
    for _ in range(n):
        k = r.random()
        if k < 0.4:
            yield condition(r, 3)
        elif k < 0.7:
            yield "if(%s, %s, %s)" % (condition(r, 1), expression(r, 2), r.choice([expression(r, 2), "1/0", "sqrt(-1)", "foo", "sin(1,2)"]))
        else:
            t = based(r)
            for _ in range(r.randint(1, 4)):
                t += r.choice([" & ", "|", " << ", ">>", " + ", " == ", "-"]) + r.choice([based(r), str(r.randint(0, 12)), "-" + based(r)])
            yield t


ZEROS = ["floor(sin(pi))", "sign(sqrt(2)^2-2)", "isprime(tan(3*pi))", "round(cos(pi/2))", "trunc(ln(e)-1)", "(sqrt(3)^2)%3"]


def equal(r, n):
    for _ in range(n):
        k = r.randint(0, 3)
        e = expression(r, r.randint(0, 3))
        if k == 0:
            name = r.choice(list(expr_ref.MANY) + list(expr_ref.PAIRS))
            count = r.randint(1, 5) if name in expr_ref.MANY else 2
            e = "%s(%s)" % (name, ", ".join(expression(r, 1) for _ in range(count)))
        elif k == 1:
            e = "%s(%s)" % (r.choice(ONE), number(r))
        z = r.choice(ZEROS)
        yield r.choice(["(%s)+%s" % (e, z), "%s+(%s)" % (z, e), "(%s)*(1-%s)" % (e, z), "max(%s,%s)" % (e, z)])[:1024]


def broken(r, n):
    signs = list("+-*/%^(),!. $#") + ["**", "é", "€", "𝛑", "1e", "e", "pi", "sin", "sin(", "x", "_a1", "\t", "..", "1.2.3", "0x1", "inf", "NaN", "2(", ")(",
                                      "<", ">", "=", "&", "|", "==", "&&", "||", "<<", "not", "not ", "_", "1_0", "if(", "0b", "0x"]
    for _ in range(n):
        s = expression(r, r.randint(1, 3))
        for _ in range(r.randint(1, 3)):
            i = r.randint(0, len(s))
            k = r.randint(0, 2)
            s = s[:i] + r.choice(signs) + s[i:] if k == 0 else s[:i] + s[i + 1:] if k == 1 else s[:i] + r.choice(signs) + s[i + 1:]
        yield s.replace("\n", " ")[:300]


MADE = {"sweep": sweep, "random": randoms, "hard": hard, "integers": integers, "logic": logic, "equal": equal, "broken": broken}


def check(job):
    """Runs one part: `count` texts of one kind from their own seed. Returns the counts and what to print."""
    kind, count, seed, command = job
    texts = list(MADE[kind](random.Random("%s %s" % (kind, seed)), count))
    ran = subprocess.run(command, input="\n".join(texts).encode() + b"\n", capture_output=True)
    got = ran.stdout.decode().replace("\r\n", "\n").split("\n")[:-1]
    bad, refused, unsure, says = 0, 0, 0, []
    if ran.returncode or len(got) != len(texts):
        bad = 1
        says.append("%s, seed %s: exit %d with %d lines for %d texts" % (kind, seed, ran.returncode, len(got), len(texts)))
    for t, g in zip(texts, got):
        w = expr_ref.value(t)
        kind = verdict(g, w)
        unsure += w is None
        refused += kind == REFUSED
        bad += kind == DIFFERS
        if kind:
            says.append("%s  %s\n   got  %s\n   want %s" % (kind, t, g, w))
    return len(texts), bad, refused, unsure, says


def limit():
    resource.setrlimit(resource.RLIMIT_AS, (4 << 30, 4 << 30))       # a reference gone wrong ends itself, not the host


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--n", type=int, default=20000)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--only", default=",".join(MADE))
    p.add_argument("command", nargs="+")
    a = p.parse_args()
    kinds = a.only.split(",")
    part = 500
    each = max(1, a.n // len(kinds) // part)
    jobs = [(k, part, "%d.%d" % (a.seed, i), a.command) for i in range(each) for k in kinds]
    total, printed = [0, 0, 0, 0], 0
    # An executor, unlike multiprocessing.Pool, fails when a worker dies.
    with concurrent.futures.ProcessPoolExecutor(max(1, os.cpu_count() // 2), initializer=limit) as pool:
        for *counts, says in pool.map(check, jobs):
            total = [x + y for x, y in zip(total, counts)]
            for line in says[:max(0, 40 - printed)]:
                print(line, flush=True)
            printed += len(says)
    print("expr_check: %d texts, %d differ, %d refused, %d the reference cannot say" % tuple(total))
    return total[1] > 0 or total[2] * SELDOM > total[0]


if __name__ == "__main__":
    sys.exit(main())
