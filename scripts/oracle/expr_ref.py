"""The reference for muharrir's expressions: the exact value of a text, by means that share nothing with src/.

    python3 -I -B scripts/oracle/expr_ref.py '0.1 + 0.2' 'sin(pi)'

It has its own parser, exact rationals (fractions.Fraction) and MPFR's functions (libmpfr.so.6 through ctypes) at PREC
bits, which is several times what scripts/oracle/exact ever uses. Two numbers closer than 2^-SNAP are taken for equal where a
step has to choose (floor, a tie), and what a sum or a sine leaves below 2^-SNAP of its operands is taken for nothing, which is
ADR 0002's convention with a smaller distance. `value(text)` gives
the line that scripts/oracle/eval_lines.cyr prints: 16 hex digits, or "!<code> <text>"; or None when it cannot say.
"""
import ctypes
import ctypes.util
import struct
import sys
from fractions import Fraction as F

PREC, SNAP = 12000, 5000
BIG = 60000                      # the bits a rational may have before it is taken as a real

_m = ctypes.CDLL(ctypes.util.find_library("mpfr") or "libmpfr.so.6")


class _T(ctypes.Structure):
    _fields_ = [("prec", ctypes.c_long), ("sign", ctypes.c_int), ("exp", ctypes.c_long), ("d", ctypes.POINTER(ctypes.c_uint64))]


_P, _I = ctypes.POINTER(_T), ctypes.c_int
ONE = "sqrt sin cos tan log log10 log2 exp asin acos atan sinh cosh tanh asinh acosh atanh".split()
TWO = "add sub mul div pow atan2".split()
for _n in ONE:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, _I]
for _n in TWO:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, _P, _I]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_clear.argtypes = [_P]
_m.mpfr_const_pi.argtypes = [_P, _I]
_m.mpfr_strtofr.argtypes = [_P, ctypes.c_char_p, ctypes.c_void_p, _I, _I]
_m.mpfr_number_p.argtypes = _m.mpfr_zero_p.argtypes = [_P]
_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_get_emin_min.restype = _m.mpfr_get_emax_max.restype = ctypes.c_long
_m.mpfr_set_emin.argtypes = _m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_set_emin(_m.mpfr_get_emin_min())
_m.mpfr_set_emax(_m.mpfr_get_emax_max())
VERSION = _m.mpfr_get_version().decode()


class Fail(Exception):
    pass


class Unsure(Exception):
    """The reference cannot say: a number past what it follows."""


class R:
    """A real at PREC bits."""
    def __init__(self):
        self.t = _T()
        _m.mpfr_init2(self.t, PREC)

    def __del__(self):
        _m.mpfr_clear(self.t)

    def exact(self):
        """The number it holds, as a rational."""
        if _m.mpfr_zero_p(self.t):
            return F(0)
        if not _m.mpfr_number_p(self.t):
            raise Unsure("not a number")
        if abs(self.t.exp) > 20000:
            raise Unsure("too large or too small")
        n = (PREC + 63) // 64
        m = sum(self.t.d[i] << (64 * i) for i in range(n))
        return F(self.t.sign * m) * F(2) ** (self.t.exp - 64 * n)


def real(x):
    if isinstance(x, R):
        return x
    a, b, r = R(), R(), R()
    _m.mpfr_strtofr(a.t, (("-" if x < 0 else "") + "%x" % abs(x.numerator)).encode(), None, 16, 0)
    _m.mpfr_strtofr(b.t, ("%x" % x.denominator).encode(), None, 16, 0)
    _m.mpfr_div(r.t, a.t, b.t, 0)
    return r


def call(name, *args):
    args = [real(a) for a in args]
    if name in ("sin", "cos", "tan") and args[0].t.exp > PREC // 3 and not _m.mpfr_zero_p(args[0].t):
        raise Unsure("an angle whose error is not small, and MPFR would take as many bits as its exponent")
    r = R()
    getattr(_m, "mpfr_" + name)(r.t, *[a.t for a in args], 0)
    if not _m.mpfr_number_p(r.t):
        raise Unsure(name)
    # The zeros of the sine and the cosine: an angle of size 1 or more, and next to nothing.
    if name in ("sin", "cos", "tan") and args[0].t.exp > -2 and r.t.exp < -SNAP:
        return F(0)
    return r


def pi():
    r = R()
    _m.mpfr_const_pi(r.t, 0)
    return r


def short(x):
    return isinstance(x, F) and x.numerator.bit_length() + x.denominator.bit_length() < BIG


def two(name, exact, a, b):
    if short(a) and short(b):
        return exact(a, b)
    r = call(name, a, b)
    # What is left of a sum that cancelled to nearly the last bit is nothing.
    if name in ("add", "sub") and not _m.mpfr_zero_p(r.t):
        if r.t.exp < max(real(x).t.exp for x in (a, b) if x != 0) - SNAP:
            return F(0)
    return r


def add(a, b): return two("add", lambda x, y: x + y, a, b)
def sub(a, b): return two("sub", lambda x, y: x - y, a, b)
def mul(a, b): return F(0) if a == 0 or b == 0 else two("mul", lambda x, y: x * y, a, b)


def div(a, b):
    if sign(b) == 0:
        raise Fail(13, "eval error: Division by zero")
    return F(0) if a == 0 else two("div", lambda x, y: x / y, a, b)


def sign(x):
    if isinstance(x, R):
        return 0 if _m.mpfr_zero_p(x.t) else x.t.sign
    return (x > 0) - (x < 0)


def cmp(a, b): return sign(sub(a, b))


def floor(x):
    if isinstance(x, F):
        return F(x.numerator // x.denominator)
    if x.t.exp > PREC - SNAP - 100:
        raise Unsure("floor of a number longer than PREC")
    q = x.exact()
    up = F(-((-q.numerator) // q.denominator))
    return up if up - q < F(1, 2 ** SNAP) else up - 1


def neg(x): return mul(F(-1), x)
def trunc(x): return neg(floor(neg(x))) if sign(x) < 0 else floor(x)


def integer(x):
    """x as an integer, or None."""
    k = floor(x)
    return int(k) if cmp(k, x) == 0 else None


def math(text): return Fail(17, "eval error: Math error: " + text)
def undefined(f): return math(f + " produced undefined result (NaN)")
def infinite(f): return math(f + " produced infinite result")


def power(a, b, f):
    if isinstance(b, F) and b == 0 or isinstance(a, F) and a == 1:
        return F(1)
    s = sign(a)
    if s == 0:
        t = sign(b)
        if t < 0:
            raise infinite(f) if f else Fail(11, "result is not a finite number: inf")
        return F(1 - t)
    k = integer(b) if isinstance(b, F) or s < 0 else None
    if s < 0 and k is None:
        raise undefined(f) if f else Fail(11, "result is not a finite number: NaN")
    if k is not None and isinstance(a, F) and (a.numerator.bit_length() + a.denominator.bit_length()) * abs(k) < BIG:
        return a ** k
    if short(a) and isinstance(b, F) and b == F(1, 2):
        return root(a)
    r = call("exp", mul(b, call("log", neg(a) if s < 0 else a)))
    return neg(r) if s < 0 and k % 2 else r


def isqrt(n):
    import math as _math
    return _math.isqrt(n)


def root(x):
    if isinstance(x, F):
        p, q = isqrt(x.numerator), isqrt(x.denominator)
        if p * p == x.numerator and q * q == x.denominator:
            return F(p, q)
    return call("sqrt", x)


def factorial(x):
    k = integer(x)
    if k is None or not 0 <= k <= 170:
        raise math("factorial requires integer 0..=170")
    r = 1
    for i in range(2, k + 1):
        r *= i
    return F(r)


def fibonacci(x):
    k = integer(x)
    if k is None or not 0 <= k <= 93:
        raise math("fibonacci requires integer 0..=93")
    a, b = 0, 1
    for _ in range(k):
        a, b = b, a + b
    return F(a)


LIMIT = 3317044064679887385961981


def prime(n):
    """Trial division, and then Lucas and base-2 (Baillie-PSW): not src/'s 13 bases. No composite below 2^64 passes, and
    none at all is known to."""
    if n < 2:
        return False
    for p in range(2, 1000):
        if p * p > n:
            return True
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d, s = d // 2, s + 1
    x = pow(2, d, n)
    if x not in (1, n - 1):
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    if isqrt(n) ** 2 == n:
        return False

    def jacobi(a, m):
        a, r = a % m, 1
        while a:
            while a % 2 == 0:
                a //= 2
                if m % 8 in (3, 5):
                    r = -r
            a, m = m, a
            if a % 4 == 3 and m % 4 == 3:
                r = -r
            a %= m
        return r if m == 1 else 0
    D = 5
    while jacobi(D, n) != -1:
        D = -D - 2 if D > 0 else -D + 2
    Q = (1 - D) // 4
    u, v, q = 1, 1, Q
    half = (n + 1) // 2
    for bit in bin(n + 1)[3:]:
        u, v, q = u * v % n, (v * v - 2 * q) % n, q * q % n
        if bit == "1":
            u, v, q = (u + v) * half % n, (D * u + v) * half % n, q * Q % n
    return u == 0


def isprime(x):
    k = integer(x)
    if k is None or k < 2:
        return F(0)
    if k % 2 == 0:
        return F(k == 2)
    if k >= LIMIT:
        raise math("isprime requires an integer below %d" % LIMIT)
    return F(prime(k))


def prevprime(x):
    k = integer(x)
    if k is None or k < 0:
        raise math("prevprime requires positive integer")
    if k <= 2:
        raise math("no prime less than 2")
    if k > LIMIT:
        raise math("prevprime requires an integer below %d" % LIMIT)
    k -= 1
    while not prime(k):
        k -= 1
    return F(k)


def gcd(a, b, least):
    import math as _math
    a, b = integer(a), integer(b)
    if a is None or b is None:
        raise math(("lcm" if least else "gcd") + " requires integers")
    g = _math.gcd(a, b)
    return F(g if not least else abs(a * b) // g if g else 0)


def order(args, j, k):
    out = []
    for a in args:
        i = 0
        while i < len(out) and cmp(out[i], a) <= 0:
            i += 1
        out.insert(i, a)
    return out[j] if j == k else div(add(out[j], out[k]), F(2))


def mean(args):
    s = F(0)
    for a in args:
        s = add(s, a)
    return div(s, F(len(args)))


def stddev(args):
    m, s = mean(args), F(0)
    for a in args:
        d = sub(a, m)
        s = add(s, mul(d, d))
    v = div(s, F(len(args)))
    return root(v) if sign(v) > 0 else F(0)


def atan2(a, b):
    s, t = sign(a), sign(b)
    if t == 0:
        return div(mul(F(s), pi()), F(2))
    if s == 0:
        return F(0) if t > 0 else pi()
    return call("atan2", a, b)


def bounded(f, x):
    s = sign(x)
    if f == "acosh":
        s = cmp(x, F(1))
        if s < 0:
            raise undefined(f)
        return call(f, x) if s else F(0)
    if f in ("asin", "acos", "atanh"):
        t = cmp(mul(F(s), x), F(1))
        if t > 0:
            raise undefined(f)
        if t < 0:
            return F(0) if f != "acos" and x == 0 else call(f, x)
        if f == "atanh":
            raise infinite(f)
        return div(mul(F(s), pi()), F(2)) if f == "asin" else F(0) if s > 0 else pi()
    if s < 0:
        raise undefined(f)
    if f == "sqrt":
        return root(x) if s else F(0)
    if s == 0:
        raise infinite(f)
    if f == "ln":
        return call("log", x)
    base = 2 if f == "log2" else 10
    if short(x):                 # an exact power
        for k in range(-1100, 1100):
            if x == F(base) ** k:
                return F(k)
    return call("log2" if f == "log2" else "log10", x)


def tangent(x):
    if sign(call("cos", x)) == 0:
        raise infinite("tan")
    return call("tan", x)


def rounded(x):
    half = F(1, 2)
    return neg(floor(add(neg(x), half))) if sign(x) < 0 else floor(add(x, half))


SIMPLE = {"abs": lambda x: neg(x) if sign(x) < 0 else x, "ceil": lambda x: neg(floor(neg(x))), "floor": floor, "round": rounded,
          "trunc": trunc, "fract": lambda x: sub(x, trunc(x)), "sign": lambda x: F(sign(x)), "sgn": lambda x: F(sign(x)),
          "deg": lambda x: div(mul(x, F(180)), pi()), "rad": lambda x: div(mul(x, pi()), F(180)), "tan": tangent,
          "factorial": factorial, "fib": fibonacci, "fibonacci": fibonacci, "isprime": isprime, "prevprime": prevprime}
for _n in "sqrt ln log log10 log2 asin acos atanh acosh".split():
    SIMPLE[_n] = lambda x, f=_n: bounded(f, x)
for _n in "sin cos exp atan sinh cosh tanh asinh".split():
    SIMPLE[_n] = lambda x, f=_n: call(f, x) if x != 0 else F(f in ("cos", "exp", "cosh"))
PAIRS = {"min": lambda a, b: order([a, b], 0, 0), "max": lambda a, b: order([a, b], 1, 1), "pow": lambda a, b: power(a, b, "pow"),
         "atan2": atan2, "gcd": lambda a, b: gcd(a, b, 0), "lcm": lambda a, b: gcd(a, b, 1)}
MANY = {"mean": mean, "avg": mean, "median": lambda a: order(a, (len(a) - 1) // 2, len(a) // 2), "stddev": stddev, "stdev": stddev}

# ── reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────
NAMES = {"*": "Star", "/": "Slash", "%": "Percent", "^": "Power", ")": "RParen", ",": "Comma", "!": "Bang"}


def parse_fail(text): return Fail(16, "eval error: Parse error: " + text)


def tokens(s):
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c in " \t\n\r":
            i += 1
            continue
        if c.isascii() and (c.isdigit() or c == "."):
            j = i
            while j < len(s) and s[j] in "0123456789.":
                j += 1
            if j < len(s) and s[j] in "eE":
                j += 1
                if j < len(s) and s[j] in "+-":
                    j += 1
                while j < len(s) and s[j] in "0123456789":
                    j += 1
            t = s[i:j]
            head, _, tail = t.lower().partition("e")
            if head.count(".") > 1 or not head.strip(".") or ("e" in t.lower() and not tail.strip("+-")):
                raise parse_fail("Invalid number: " + t)
            tok, i = ("n", t), j
        elif c.isascii() and (c.isalpha() or c == "_"):
            j = i
            while j < len(s) and s[j].isascii() and (s[j].isalnum() or s[j] == "_"):
                j += 1
            tok, i = ("i", s[i:j]), j
        elif s.startswith("**", i):
            tok, i = ("^", "**"), i + 2
        elif c in "+-*/%^(),!":
            tok, i = (c, c), i + 1
        else:
            raise parse_fail("Unexpected character: " + c)
        k = tok[0]
        last, before = out[-1][0] if out else "", out[-2][0] if len(out) > 1 else ""
        if (last == "n" and k in "(i" or last == ")" and k in "(in" or last == "%" and k in "(i" and before in ("n", ")")):
            out.append(("*", "*"))
        out.append(tok)
    return out


class Reader:
    """Evaluates as it reads, as abaco does; or, `dry`, reads alone."""
    def __init__(self, toks, dry=False):
        self.t, self.i, self.dry = toks + [("", "")], 0, dry
        self.last = ""                                   # the function that was evaluated last, if nothing came after it

    def do(self, f, *args):
        self.last = ""
        return F(0) if self.dry else f(*args)

    def named(self, name, f, *args):
        x = self.do(f, *args)
        self.last = name
        return x

    def kind(self, k=0): return self.t[min(self.i + k, len(self.t) - 1)][0]

    def expr(self, depth):
        if depth >= 256:
            raise parse_fail("Expression too deeply nested")
        x = self.term(depth)
        while self.kind() in ("+", "-"):
            op = self.kind()
            self.i += 1
            y = self.term(depth)
            x = self.do(add if op == "+" else sub, x, y)
        return x

    def term(self, depth):
        x = self.power(depth)
        while self.kind() in ("*", "/", "%"):
            op = self.kind()
            self.i += 1
            if op == "%" and self.kind() in ("", ")", ",", "+", "-", "*", "/", "%", "^"):
                x = self.do(div, x, F(100))
                continue
            y = self.power(depth)
            x = self.do({"*": mul, "/": div, "%": lambda a, b: sub(a, mul(b, trunc(div(a, b))))}[op], x, y)
        return x

    def power(self, depth):
        x = self.unary(depth)
        while self.kind() == "!":
            self.i += 1
            x = self.do(factorial, x)
        if self.kind() == "^":
            self.i += 1
            return self.do(power, x, self.power(depth), "")
        return x

    def unary(self, depth):
        minus = False
        while self.kind() in ("+", "-"):
            minus ^= self.kind() == "-"
            self.i += 1
        x = self.primary(depth)
        return self.do(neg, x) if minus else x

    def primary(self, depth):
        k, t = self.t[min(self.i, len(self.t) - 1)]
        if k == "":
            raise Fail(18, "eval error: Invalid expression")
        if k in NAMES:
            raise parse_fail("Unexpected token: " + NAMES[k])
        self.i += 1
        self.last = ""
        if k == "n":
            head, _, e = t.lower().partition("e")
            if self.dry:
                return F(0)
            if abs(int(e or 0)) > 5000:
                if F(head.strip(".") or "0") == 0:
                    return F(0)
                raise Unsure("a far literal")
            return F(("0" if head[0] == "." else "") + head + ("0" if head[-1] == "." else "")) * F(10) ** int(e or 0)
        if k == "(":
            x = self.expr(depth + 1)
            self.close()
            return x
        if self.kind() == "(":
            return self.call(t, depth)
        if t in ("pi", "PI"):
            return pi()
        if t in ("tau", "TAU"):
            return mul(F(2), pi())
        if t in ("e", "E"):
            return call("exp", F(1))
        raise Fail(15, "eval error: Unknown variable: " + t)

    def close(self):
        if self.kind() != ")":
            raise parse_fail("Missing closing parenthesis")
        self.i += 1

    def call(self, f, depth):
        self.i += 1
        args = []
        if self.kind() not in (")", ""):
            args.append(self.expr(depth + 1))
            while self.kind() == ",":
                self.i += 1
                args.append(self.expr(depth + 1))
        self.close()
        if f in SIMPLE:
            if len(args) != 1:
                raise parse_fail("Function %s expects 1 argument, got %d" % (f, len(args)))
            return self.named(f, SIMPLE[f], *args)
        if f in PAIRS:
            if len(args) != 2:
                raise parse_fail("Function %s expects 2 arguments, got %d" % (f, len(args)))
            return self.named(f, PAIRS[f], *args)
        if f in MANY:
            if not args:
                raise parse_fail("Function %s requires at least 1 argument" % f)
            return self.named(f, MANY[f], args)
        raise Fail(14, "eval error: Unknown function: " + f)


def nearest(q):
    """The f64 nearest the rational q as an integer of its bits, ties to even and no −0."""
    if q == 0:
        return 0
    a = abs(q)
    e = a.numerator.bit_length() - a.denominator.bit_length()
    if F(2) ** e > a:
        e -= 1
    e = max(e, -1022)
    if e > 1023:
        m = 1 << 53
        e = 1023
    else:
        m = round(a / F(2) ** (e - 52))          # Fraction's round is to even
    if m == 0:
        return 0
    b = ((e + 1022) << 52) + m
    return min(b, 0x7ff0000000000000) | (q < 0) << 63


def to_bits(x):
    if isinstance(x, F):
        return nearest(x)
    if _m.mpfr_zero_p(x.t) or x.t.exp < -1080:
        return 0
    if x.t.exp > 1100:
        return 0x7ff0000000000000 | (x.t.sign < 0) << 63
    q = x.exact()
    d = abs(q) / 2 ** SNAP
    lo, hi = nearest(q - d), nearest(q + d)
    return lo if lo == hi or lo & 1 == 0 else hi


def value(text):
    s = text.strip()
    toks = None
    try:
        if not s:
            raise Fail(8, "empty expression")
        if len(s.encode()) > 1024:
            raise Fail(9, "expression too long (%d bytes, max 1024)" % len(s.encode()))
        if "(" in s:
            for f in ("binomial", "choose", "nextprime", "totient"):
                if f in s:
                    raise Fail(10, "function not supported in editor fields: " + f)
        toks = tokens(s)
        r = Reader(toks)
        x = r.expr(0)
        if r.i < len(toks):
            raise parse_fail("Unexpected token at position %d" % r.i)
        b = to_bits(x)
        if b & 0x7ff0000000000000 == 0x7ff0000000000000:
            if r.last:                                   # a function's own check, and not the final one
                raise infinite(r.last)
            raise Fail(11, "result is not a finite number: " + ("-inf" if b >> 63 else "inf"))
        return "%016x" % b
    except Fail as e:
        if e.args[0] == 11 and toks is not None:         # no error to abaco, so one of form that follows is the error
            r = Reader(toks, dry=True)
            try:
                r.expr(0)
                if r.i < len(toks):
                    raise parse_fail("Unexpected token at position %d" % r.i)
            except Fail as form:
                e = form
        return "!%d %s" % e.args
    except Unsure:
        return None


if __name__ == "__main__":
    for text in sys.argv[1:]:
        v = value(text)
        shown = "" if v is None or v[0] == "!" else repr(struct.unpack(">d", bytes.fromhex(v))[0])
        print(text, "->", v, shown)
