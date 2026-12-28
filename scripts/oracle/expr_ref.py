"""The reference for muharrir's expressions: the exact value of a text, by means that share nothing with src/ or abaco.

    python3 -I -B scripts/oracle/expr_ref.py '0.1 + 0.2' 'sin(pi)' 'if(0.1+0.2 == 0.3, 1, 2)'

What a text means is what abaco 2.11 documents: its grammar, its functions and where each is defined. What its value is comes
from here: a parser of its own, exact rationals (fractions.Fraction), number theory on Python's integers, and MPFR's functions
(libmpfr.so.6 through ctypes) at PREC bits, which is several times what abaco ever uses. Two numbers closer than 2^-SNAP are
taken for equal where a step has to choose (floor, a comparison, a tie), and what a sum or a sine leaves below 2^-SNAP of its
operands is taken for nothing, which is the convention of abaco's ADR 0005 with a smaller distance. An infinity or a NaN on the
way is a Python float, and goes by IEEE 754.

`value(text)` gives the line that scripts/oracle/eval_lines.cyr prints, 16 hex digits, or "!<code> <why>" where there is no
value; or None when it cannot say. Which of a text's errors is named is each program's own affair.
"""
import ctypes
import ctypes.util
import functools
import math
import re
import struct
import sys
from fractions import Fraction as F

PREC, SNAP = 12000, 5000
BIG = 60000                      # the bits a rational may have before it is taken as a real

_m = ctypes.CDLL(ctypes.util.find_library("mpfr") or "libmpfr.so.6")


class _T(ctypes.Structure):
    _fields_ = [("prec", ctypes.c_long), ("sign", ctypes.c_int), ("exp", ctypes.c_long), ("d", ctypes.POINTER(ctypes.c_uint64))]


_P, _I = ctypes.POINTER(_T), ctypes.c_int
ONE = "sqrt sin cos tan log log10 log2 exp asin acos atan sinh cosh tanh asinh acosh atanh cbrt gamma erf erfc".split()
TWO = "add sub mul div pow atan2".split()
for _n in ONE:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, _I]
for _n in TWO:
    getattr(_m, "mpfr_" + _n).argtypes = [_P, _P, _P, _I]
_m.mpfr_init2.argtypes = [_P, ctypes.c_long]
_m.mpfr_clear.argtypes = [_P]
_m.mpfr_const_pi.argtypes = [_P, _I]
_m.mpfr_lgamma.argtypes = [_P, ctypes.POINTER(_I), _P, _I]
_m.mpfr_nextabove.argtypes = _m.mpfr_nextbelow.argtypes = [_P]
_m.mpfr_strtofr.argtypes = [_P, ctypes.c_char_p, ctypes.c_void_p, _I, _I]
_m.mpfr_number_p.argtypes = _m.mpfr_zero_p.argtypes = [_P]
_m.mpfr_get_version.restype = ctypes.c_char_p
_m.mpfr_get_emin_min.restype = _m.mpfr_get_emax_max.restype = ctypes.c_long
_m.mpfr_set_emin.argtypes = _m.mpfr_set_emax.argtypes = [ctypes.c_long]
_m.mpfr_set_emin(_m.mpfr_get_emin_min())
_m.mpfr_set_emax(_m.mpfr_get_emax_max())
VERSION = _m.mpfr_get_version().decode()
sys.setrecursionlimit(20000)
INF, NAN = math.inf, math.nan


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
    if name == "gamma" and args[0].t.exp > 24:
        raise Unsure("a gamma that takes too long")
    r = R()
    getattr(_m, "mpfr_" + name)(r.t, *[a.t for a in args], 0)
    if not _m.mpfr_number_p(r.t):
        raise Unsure(name)
    if name in ("exp", "erfc") and _m.mpfr_zero_p(r.t):     # below MPFR's range, and not nothing
        _m.mpfr_nextabove(r.t)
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


def special(*args): return any(isinstance(x, float) for x in args)


def stand(x):
    """What stands for x beside an infinity or a NaN: only a real number's sign counts."""
    return x if isinstance(x, float) else float(sign(x))


def beside(f, a, b):
    """f of two numbers, one of them an infinity or a NaN."""
    r = f(stand(a), stand(b))
    return r if math.isinf(r) or math.isnan(r) else F(int(r))


def add(a, b): return beside(lambda x, y: x + y, a, b) if special(a, b) else two("add", lambda x, y: x + y, a, b)
def sub(a, b): return beside(lambda x, y: x - y, a, b) if special(a, b) else two("sub", lambda x, y: x - y, a, b)


def mul(a, b):
    if special(a, b):
        return beside(lambda x, y: x * y, a, b)
    return F(0) if a == 0 or b == 0 else two("mul", lambda x, y: x * y, a, b)


def div(a, b):
    if special(a, b):
        if not special(b) and sign(b) == 0:
            raise Fail(13, "eval error: Division by zero")
        return beside(lambda x, y: x / y, a, b)
    if sign(b) == 0:
        raise Fail(13, "eval error: Division by zero")
    return F(0) if a == 0 else two("div", lambda x, y: x / y, a, b)


def mod(a, b):
    """Floored: a - b*floor(a/b), with the sign of b (Knuth, TAOCP vol. 1, 1.2.4)."""
    if special(a, b):
        if special(a) or b != b:
            div(a, b)                                      # for a b of 0
            return NAN
        return a if stand(a) * stand(b) >= 0 else b
    return sub(a, mul(b, floor(div(a, b))))


def sign(x):
    if isinstance(x, R):
        return 0 if _m.mpfr_zero_p(x.t) else x.t.sign
    return (x > 0) - (x < 0)


def cmp(a, b):
    """The sign of a - b. Neither is a NaN."""
    if special(a, b):
        x, y = (a if isinstance(a, float) else 0.0), (b if isinstance(b, float) else 0.0)
        return (x > y) - (x < y)
    return sign(sub(a, b))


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


def refused(text): return Fail(17, "eval error: Math error: " + text)


def power(a, b):
    if special(a, b):                                      # C's table (C11 F.10.4.4), on numbers that stand for a and b
        def near(x):                                       # its size against 1
            return x if isinstance(x, float) else sign(x) * 2.0 ** cmp(SIMPLE["abs"](x), F(1))

        def parity(x):
            k = None if isinstance(x, float) else integer(x)
            return x if isinstance(x, float) else sign(x) * (1.0 if k is not None and k % 2 else 2.0)
        r = math.pow(near(a), parity(b))
        return r if math.isinf(r) or math.isnan(r) else F(int(r))
    if isinstance(b, F) and b == 0 or isinstance(a, F) and a == 1:
        return F(1)
    s = sign(a)
    if s == 0:
        t = sign(b)
        return INF if t < 0 else F(1 - t)
    k = integer(b) if isinstance(b, F) or s < 0 else None
    if s < 0 and k is None:
        return NAN
    if k is not None and isinstance(a, F) and (a.numerator.bit_length() + a.denominator.bit_length()) * abs(k) < BIG:
        return a ** k
    if short(a) and isinstance(b, F) and b == F(1, 2):
        return root(a)
    r = call("exp", mul(b, call("log", neg(a) if s < 0 else a)))
    return neg(r) if s < 0 and k % 2 else r


def root(x):
    if isinstance(x, F):
        p, q = math.isqrt(x.numerator), math.isqrt(x.denominator)
        if p * p == x.numerator and q * q == x.denominator:
            return F(p, q)
    return call("sqrt", x)


def gamma(x):
    k = integer(x)
    if k is not None and k <= 0:
        return NAN if k else INF
    if k is not None and k <= 1024:
        return F(math.factorial(k - 1))
    return call("gamma", x)


def lgamma(x):
    k = integer(x)
    if k is not None and k <= 0:
        return INF
    if k in (1, 2):
        return F(0)
    x, r, s = real(x), R(), _I()
    if x.t.exp > 24:
        raise Unsure("a gamma that takes too long")
    _m.mpfr_lgamma(r.t, ctypes.byref(s), x.t, 0)
    return r


def factorial(x):
    """x!, and gamma(x + 1) for an x that is no integer, as far as it is an f64."""
    k = integer(x)
    if k is not None and not 0 <= k <= 170 or cmp(x, F(171)) >= 0:
        raise refused("factorial of a negative integer, or past the largest f64")
    r = gamma(add(x, F(1)))
    if to_bits(r) & INFINITE == INFINITE:
        raise refused("factorial past the largest f64")
    return r


def whole(x, name, least=-2 ** 63, most=2 ** 63 - 1):
    """x as an integer that `name` takes."""
    k = None if special(x) else integer(x)
    if k is None or not least <= k <= most:
        raise refused(name + " takes integers from %d to %d" % (least, most))
    return k


def fits(k, name):
    if not -2 ** 63 <= k < 2 ** 63:
        raise refused(name + " past the largest integer")
    return F(k)


def fibonacci(x):
    a, b = 0, 1
    for _ in range(whole(x, "fibonacci", 0, 92)):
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
    if math.isqrt(n) ** 2 == n:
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
    if prime(k) and k >= LIMIT:
        raise refused("isprime cannot prove a prime from %d on" % LIMIT)
    return F(prime(k))


def next_to(x, step, name):
    k = whole(x, name, 0) + step
    while k > 1 and not prime(k) or k in (0, 1) and step > 0:
        k += step
    if k < 2:
        raise refused("no prime less than 2")
    return fits(k, name)


def factors(n):
    """The prime factors of n >= 1 as {p: e}: by trial, and past 2,000 by J. M. Pollard's rho (BIT 15, 1975, 331-334)."""
    out = {}

    def split(m):
        if m == 1:
            return
        if prime(m):
            out[m] = out.get(m, 0) + 1
            return
        for c in range(1, 1000):
            x = y = 2
            d = 1
            while d == 1:
                x = (x * x + c) % m
                y = (y * y + c) % m
                y = (y * y + c) % m
                d = math.gcd(x - y, m)
            if d != m:
                split(d)
                return split(m // d)
        raise Unsure("a number that rho does not split")
    for p in range(2, 2000):
        while n % p == 0:
            n //= p
            out[p] = out.get(p, 0) + 1
    split(n)
    return out


def totient(x):
    n = whole(x, "totient", 0)
    return F(math.prod(p ** (e - 1) * (p - 1) for p, e in factors(n).items())) if n else F(0)


def of_factors(name, f):
    return lambda x: fits(f(factors(whole(x, name, 1))), name)


def carmichael(t):
    return math.lcm(*[p ** (e - 1) * (p - 1) // (2 if p == 2 and e > 2 else 1) for p, e in t.items()])


def jacobi(a, m):
    """The symbol (a/m) from its definition: the product of a^((p-1)/2) mod p over the primes p of m."""
    a, m = whole(a, "jacobi"), whole(m, "jacobi", 1)
    if m % 2 == 0:
        raise refused("jacobi takes an odd modulus")
    r = 1
    for p, e in factors(m).items():
        k = pow(a, (p - 1) // 2, p)
        r *= (k - p if k == p - 1 else k) ** e
    return F(r)


def modpow(a, b, m):
    a, b, m = whole(a, "modpow"), whole(b, "modpow"), whole(m, "modpow", 1)
    if b < 0 and math.gcd(a, m) != 1:
        raise refused("no inverse")
    return F(pow(a, b, m))


def chosen(ordered):
    def f(n, k):
        n, k = whole(n, "binomial", 0), whole(k, "binomial", 0)
        k = k if ordered or k > n else min(k, n - k)
        if min(k, n - k) > 70 or ordered and k > 70 and k <= n:            # 2^70 at the least
            raise refused("binomial past the largest integer")
        return fits((math.perm if ordered else math.comb)(n, k), "binomial")
    return f


def common(least):
    def f(args):
        name = "lcm" if least else "gcd"
        ks = [whole(SIMPLE["abs"](a), name, 0) if not special(a) else whole(a, name) for a in args]
        if not least:
            return F(math.gcd(*ks))
        return fits(math.lcm(*ks), name)
    return f


BITS = {"&": lambda x, y: x & y, "|": lambda x, y: x | y, "xor": lambda x, y: x ^ y, ">>": lambda x, y: x >> y}


def bits(op, a, b):
    """The operators of bits, on integers below 2^53 in size, a negative one in two's complement without end."""
    a, b = whole(a, op, 1 - 2 ** 53, 2 ** 53 - 1), whole(b, op, 1 - 2 ** 53, 2 ** 53 - 1)
    if op in ("<<", ">>") and b < 0:
        raise refused("a shift by a negative number")
    if op == "<<":
        if a and b > 63:
            raise refused("a shift past the largest integer")
        return fits(a << b if a else 0, op)
    return F(BITS[op](a, b))


COMPARE = {"<": lambda s: s < 0, "<=": lambda s: s <= 0, ">": lambda s: s > 0, ">=": lambda s: s >= 0, "==": lambda s: s == 0,
           "!=": lambda s: s != 0}


def compare(op, a, b):
    if a != a or b != b:                                   # a NaN is unlike everything
        return F(op == "!=")
    return F(COMPARE[op](cmp(a, b)))


def order(args, j, k):
    if any(a != a for a in args):
        return NAN
    out = sorted(args, key=functools.cmp_to_key(cmp))
    return out[j] if j == k else div(add(out[j], out[k]), F(2))


def clamp(x, lo, hi):
    if lo == lo and hi == hi and cmp(lo, hi) > 0:
        raise refused("clamp between bounds that are not in order")
    return order([x, lo, hi], 1, 1)


def mean(args):
    s = F(0)
    for a in args:
        s = add(s, a)
    return div(s, F(len(args)))


def spread(args, less, squared):
    """The variance over n - less, or its root."""
    if special(*args):
        return NAN
    m, s = mean(args), F(0)
    for a in args:
        d = sub(a, m)
        s = add(s, mul(d, d))
    v = div(s, F(len(args) - less))
    return v if squared else root(v) if sign(v) > 0 else F(0)


def atan2(a, b):
    if special(a, b):
        if a != a or b != b:
            return NAN
        return mul(pi(), F(round(math.atan2(stand(a), stand(b)) * 4 / math.pi), 4))
    s, t = sign(a), sign(b)
    if t == 0:
        return div(mul(F(s), pi()), F(2))
    if s == 0:
        return F(0) if t > 0 else pi()
    return call("atan2", a, b)


def hypot(a, b):
    if special(a, b):
        return INF if any(isinstance(x, float) and math.isinf(x) for x in (a, b)) else NAN
    return root(add(mul(a, a), mul(b, b)))


def bounded(f, x):
    s = sign(x)
    if f == "acosh":
        s = cmp(x, F(1))
        return NAN if s < 0 else call(f, x) if s else F(0)
    if f in ("asin", "acos", "atanh"):
        t = cmp(mul(F(s), x), F(1))
        if t > 0:
            return NAN
        if t < 0:
            return F(0) if f != "acos" and x == 0 else call(f, x)
        if f == "atanh":
            return s * INF
        return div(mul(F(s), pi()), F(2)) if f == "asin" else F(0) if s > 0 else pi()
    if s < 0:
        return NAN
    if f == "sqrt":
        return root(x) if s else F(0)
    if s == 0:
        return -INF
    if f == "ln":
        return call("log", x)
    base = 2 if f == "log2" else 10
    if short(x):                 # an exact power
        for k in range(-1100, 1100):
            if x == F(base) ** k:
                return F(k)
    return call("log2" if f == "log2" else "log10", x)


def logarithm(x, b):
    """ln x / ln b."""
    if special(x, b):
        raise Unsure("a logarithm of or to an infinity")
    if sign(b) <= 0 or cmp(b, F(1)) == 0 or sign(x) < 0:
        return NAN
    if sign(x) == 0:
        return -cmp(b, F(1)) * INF
    return div(bounded("ln", x), bounded("ln", b)) if cmp(x, F(1)) else F(0)


def tangent(x):
    if x == 0:
        return F(0)
    if sign(call("cos", x)) == 0:
        return sign(call("sin", x)) * INF
    return call("tan", x)


def rounded(x):
    half = F(1, 2)
    return neg(floor(add(neg(x), half))) if sign(x) < 0 else floor(add(x, half))


SIMPLE = {"abs": lambda x: neg(x) if sign(x) < 0 else x, "ceil": lambda x: neg(floor(neg(x))), "floor": floor, "round": rounded,
          "trunc": trunc, "fract": lambda x: sub(x, floor(x)), "sign": lambda x: F(sign(x)), "sgn": lambda x: F(sign(x)),
          "deg": lambda x: div(mul(x, F(180)), pi()), "rad": lambda x: div(mul(x, pi()), F(180)), "tan": tangent,
          "cbrt": lambda x: call("cbrt", x) if x != 0 else x, "erf": lambda x: call("erf", x) if x != 0 else x,
          "erfc": lambda x: call("erfc", x), "gamma": gamma, "lgamma": lgamma,
          "factorial": factorial, "fib": fibonacci, "fibonacci": fibonacci, "isprime": isprime, "totient": totient,
          "nextprime": lambda x: next_to(x, 1, "nextprime"), "prevprime": lambda x: next_to(x, -1, "prevprime"),
          "isqrt": lambda x: F(math.isqrt(whole(x, "isqrt", 0))),
          "sigma": of_factors("sigma", lambda t: math.prod((p ** (e + 1) - 1) // (p - 1) for p, e in t.items())),
          "numdiv": of_factors("numdiv", lambda t: math.prod(e + 1 for e in t.values())),
          "mobius": of_factors("mobius", lambda t: 0 if max(t.values(), default=0) > 1 else (-1) ** len(t)),
          "carmichael": of_factors("carmichael", carmichael)}
WHOLE = "factorial fib fibonacci nextprime prevprime totient isqrt sigma numdiv mobius carmichael".split()
for _n in "sqrt ln log log10 log2 asin acos atanh acosh".split():
    SIMPLE[_n] = lambda x, f="log10" if _n == "log" else _n: bounded(f, x)
for _n in "sin cos exp atan sinh cosh tanh asinh".split():
    SIMPLE[_n] = lambda x, f=_n: call(f, x) if x != 0 else F(f in ("cos", "exp", "cosh"))
PAIRS = {"pow": power, "atan2": atan2, "mod": mod, "hypot": hypot, "log": logarithm, "binomial": chosen(0), "choose": chosen(0),
         "perm": chosen(1), "jacobi": jacobi, "modinv": lambda a, m: modpow(a, F(-1), m), "xor": lambda a, b: bits("xor", a, b)}
THREES = {"clamp": clamp, "lerp": lambda a, b, t: add(a, mul(t, sub(b, a))), "modpow": modpow}
MANY = {"mean": mean, "avg": mean, "median": lambda a: order(a, (len(a) - 1) // 2, len(a) // 2),
        "stddev": lambda a: spread(a, 0, 0), "stdev": lambda a: spread(a, 0, 0)}
SOME = {"min": lambda a: order(a, 0, 0), "max": lambda a: order(a, len(a) - 1, len(a) - 1), "gcd": common(0), "lcm": common(1),
        "svar": lambda a: spread(a, 1, 1), "sstdev": lambda a: spread(a, 1, 0)}
# What the functions of one real number make of an infinity: of +inf, and of -inf.
AT_INFINITY = {"abs": (INF, INF), "floor": (INF, -INF), "ceil": (INF, -INF), "round": (INF, -INF), "trunc": (INF, -INF),
               "exp": (INF, F(0)), "sqrt": (INF, NAN), "ln": (INF, NAN), "log": (INF, NAN), "log2": (INF, NAN), "log10": (INF, NAN),
               "sin": (NAN, NAN), "cos": (NAN, NAN), "tan": (NAN, NAN), "asin": (NAN, NAN), "acos": (NAN, NAN),
               "sinh": (INF, -INF), "cosh": (INF, INF), "tanh": (F(1), F(-1)), "asinh": (INF, -INF), "cbrt": (INF, -INF),
               "erf": (F(1), F(-1)), "erfc": (F(0), F(2)), "deg": (INF, -INF), "rad": (INF, -INF), "sign": (F(1), F(-1)),
               "sgn": (F(1), F(-1))}


def simple(f, x):
    if not special(x):
        return SIMPLE[f](x)
    if f in WHOLE:
        raise refused(f + " takes integers")
    if f == "atan" and x == x:
        return div(mul(F(sign(x)), pi()), F(2))
    if x == x and f in AT_INFINITY:
        return AT_INFINITY[f][x < 0]
    if x != x and f not in ("isprime", "sign", "sgn"):
        return NAN
    raise Unsure(f + " of an infinity or a NaN")


# ── reading ─────────────────────────────────────────────────────────────────────────────────────────────────────────
# abaco's docs/architecture/005-operator-precedence.md, from the loosest to the tightest; `not` is level 3.
LEVEL = {"||": 1, "&&": 2, "<": 4, "<=": 4, ">": 4, ">=": 4, "==": 4, "!=": 4, "|": 5, "&": 6, "<<": 7, ">>": 7, "+": 8, "-": 8,
         "*": 9, "/": 9, "%": 9}
SIGNS = ["**", "<=", ">=", "==", "!=", "&&", "||", "<<", ">>"] + list("+-*/%^(),!<>&|")         # the longest first
_D = "[0-9]+(?:_[0-9]+)*"
LITERAL = re.compile("0[xX][0-9a-fA-F]+(?:_[0-9a-fA-F]+)*|0[oO][0-7]+(?:_[0-7]+)*|0[bB][01]+(?:_[01]+)*"
                     r"|(?:%s(?:\.(?:%s)?)?|\.%s)(?:[eE][+-]?%s)?" % (_D, _D, _D, _D))
NAME = re.compile("[A-Za-z_][A-Za-z0-9_]*")


def parse_fail(text): return Fail(16, "eval error: Parse error: " + text)


def tokens(s):
    out, i = [], 0
    while i < len(s):
        if s[i] in " \t\n\r":
            i += 1
            continue
        lit, name = LITERAL.match(s, i), NAME.match(s, i)
        if lit:
            tok, i = ("n", lit[0].replace("_", "")), lit.end()
        elif name:
            tok, i = ("not" if name[0] == "not" else "i", name[0]), name.end()
        else:
            sign_ = next((x for x in SIGNS if s.startswith(x, i)), None)
            if sign_ is None:
                raise parse_fail("Unexpected character: " + s[i])
            tok, i = ("^" if sign_ == "**" else sign_, sign_), i + len(sign_)
        last = out[-1][0] if out else ""
        if last == "n" and tok[0] in "(i" or last == ")" and tok[0] in "(in":
            out.append(("*", "*"))
        out.append(tok)
    if len(out) > 1024:
        raise parse_fail("Too many parts")
    return out


def literal(t):
    """A number's exact value."""
    if t[:2].lower() in ("0x", "0o", "0b"):
        k = int(t[2:], {"x": 16, "o": 8, "b": 2}[t[1].lower()])
        if k > 2 ** 53:
            raise refused("an integer literal past 2^53")
        return F(k)
    head, _, e = t.lower().partition("e")
    if abs(int(e or 0)) > 5000:
        if F(head.strip(".") or "0") == 0:
            return F(0)
        raise Unsure("a far literal")
    return F(("0" if head[0] == "." else "") + head + ("0" if head[-1] == "." else "")) * F(10) ** int(e or 0)


class Reader:
    """Makes a tree of a text: a tuple of a function and its operands, which are trees. Names and counts are checked here, so
    also in a part that is not evaluated."""
    def __init__(self, toks): self.t, self.i = toks, 0

    def kind(self): return self.t[self.i][0] if self.i < len(self.t) else ""

    def expr(self, depth):
        if depth >= 256:
            raise parse_fail("Expression too deeply nested")
        return self.level(1, depth)

    def level(self, n, depth):
        if n == 10:
            return self.power(depth)
        if n == 3:
            if self.kind() != "not":
                return self.level(4, depth)
            self.i += 1
            x = self.level(3, depth)
            return lambda: F(1 - truth(x()))
        x = self.level(n + 1, depth)
        while LEVEL.get(self.kind()) == n:
            op = self.kind()
            self.i += 1
            if op == "%" and self.kind() not in ("n", "i", "(", "!"):
                x = (lambda a: lambda: div(a(), F(100)))(x)
                continue
            y = self.level(n + 1, depth)
            if n == 4 and LEVEL.get(self.kind()) == 4:
                raise parse_fail("Comparisons do not chain")
            x = joined(op, x, y)
        return x

    def power(self, depth):
        x = self.unary(depth)
        while self.kind() == "!":
            self.i += 1
            x = (lambda a: lambda: simple("factorial", a()))(x)
        if self.kind() == "^":
            if depth >= 256:
                raise parse_fail("Expression too deeply nested")
            self.i += 1
            y = self.power(depth + 1)
            return lambda: power(x(), y())
        return x

    def unary(self, depth):
        minus = False
        while self.kind() in ("+", "-"):
            if depth >= 256:
                raise parse_fail("Expression too deeply nested")
            minus ^= self.kind() == "-"
            self.i += 1
            depth += 1
        x = self.primary(depth)
        return (lambda: neg(x())) if minus else x

    def primary(self, depth):
        k = self.kind()
        if k == "":
            raise Fail(18, "eval error: Invalid expression")
        t = self.t[self.i][1]
        if k not in ("n", "i", "("):
            raise parse_fail("Unexpected token: " + t)
        self.i += 1
        if k == "n":
            if t[:2].lower() in ("0x", "0o", "0b"):
                literal(t)                                 # refused wherever it stands
            return lambda: literal(t)
        if k == "(":
            x = self.expr(depth + 1)
            self.close()
            return x
        if self.kind() == "(":
            return self.call(t, depth)
        if t in ("pi", "PI"):
            return pi
        if t in ("tau", "TAU"):
            return lambda: mul(F(2), pi())
        if t in ("e", "E"):
            return lambda: call("exp", F(1))
        raise Fail(15, "eval error: Unknown variable: " + t)

    def close(self):
        if self.kind() != ")":
            raise parse_fail("Missing closing parenthesis")
        self.i += 1

    def call(self, f, depth):
        self.i += 1
        args = []
        if self.kind() != ")":
            args.append(self.expr(depth + 1))
            while self.kind() == ",":
                self.i += 1
                args.append(self.expr(depth + 1))
        self.close()
        n = len(args)
        if f == "log" and n == 2:
            return lambda: PAIRS[f](*[a() for a in args])
        if f in SIMPLE and n == 1:
            return lambda: simple(f, args[0]())
        if f in PAIRS and f != "log" and n == 2 or f in THREES and n == 3:
            return lambda: {**PAIRS, **THREES}[f](*[a() for a in args])
        if f == "if" and n == 3:
            return lambda: args[1]() if truth(args[0]()) else args[2]()
        if f in MANY and 1 <= n <= 32 or f in SOME and 2 <= n <= 32:
            return lambda: {**MANY, **SOME}[f]([a() for a in args])
        if f in SIMPLE or f in PAIRS or f in THREES or f in MANY or f in SOME or f == "if":
            raise parse_fail("Function %s got the wrong number of arguments" % f)
        raise Fail(14, "eval error: Unknown function: " + f)


def truth(x): return x != x or sign(x) != 0


def joined(op, x, y):
    """The tree of x `op` y. Of && and || the right side is evaluated only where the left does not decide."""
    if op == "&&":
        return lambda: F(truth(x()) and truth(y()))
    if op == "||":
        return lambda: F(truth(x()) or truth(y()))
    if op in COMPARE:
        return lambda: compare(op, x(), y())
    if op in ("&", "|", "<<", ">>"):
        return lambda: bits(op, x(), y())
    f = {"+": add, "-": sub, "*": mul, "/": div, "%": mod}[op]
    return lambda: f(x(), y())


INFINITE = 0x7ff0000000000000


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
    try:
        if not s:
            raise Fail(8, "empty expression")
        if len(s.encode()) > 1024:
            raise Fail(9, "expression too long (%d bytes, max 1024)" % len(s.encode()))
        r = Reader(tokens(s))
        x = r.expr(0)
        if r.i < len(r.t):
            raise parse_fail("Unexpected token: " + r.t[r.i][1])
        x = x()
        b = to_bits(x) if not special(x) else 0
        if special(x) or b & INFINITE == INFINITE:
            raise Fail(11, "result is not a finite number: " + ("NaN" if x != x else "-inf" if sign(x) < 0 else "inf"))
        return "%016x" % b
    except Fail as e:
        return "!%d %s" % e.args
    except Unsure:
        return None


if __name__ == "__main__":
    for text in sys.argv[1:]:
        v = value(text)
        shown = "" if v is None or v[0] == "!" else repr(struct.unpack(">d", bytes.fromhex(v))[0])
        print(text, "->", v, shown)
