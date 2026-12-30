"""Parse, rebuild and disassemble the game's Lua 5.2 bytecode (32-bit, little endian).

  luac52.py roundtrip <scripts dir>   rebuild every script and compare with the original
  luac52.py dis <file.lua>            readable disassembly
"""
import os, struct, sys

HEADER = bytes.fromhex("1b4c7561520001040404080019930d0a1a0a")
OPS = ("MOVE LOADK LOADKX LOADBOOL LOADNIL GETUPVAL GETTABUP GETTABLE SETTABUP SETUPVAL SETTABLE "
       "NEWTABLE SELF ADD SUB MUL DIV MOD POW UNM NOT LEN CONCAT JMP EQ LT LE TEST TESTSET CALL "
       "TAILCALL RETURN FORLOOP FORPREP TFORCALL TFORLOOP SETLIST CLOSURE VARARG EXTRAARG").split()
ABX = {"LOADK", "LOADKX", "CLOSURE"}
ASBX = {"JMP", "FORLOOP", "FORPREP", "TFORLOOP"}


class Func:
    """Constants are None, bool, ('n', 8 raw bytes) or bytes; numbers stay raw so they rebuild exactly."""


class Reader:
    def __init__(self, data):
        self.b, self.o = data, 0

    def take(self, n):
        if n < 0 or self.o + n > len(self.b):
            raise ValueError("truncated bytecode")
        self.o += n
        return self.b[self.o - n:self.o]

    def u32(self):
        return struct.unpack("<I", self.take(4))[0]

    def words(self):
        n = self.u32()
        return list(struct.unpack("<%dI" % n, self.take(4 * n)))

    def string(self):
        n = self.u32()
        if not n:
            return None
        s = self.take(n)
        if s[-1]:
            raise ValueError("unterminated string")
        return s[:-1]

    def const(self):
        t = self.take(1)[0]
        if t == 0:
            return None
        if t == 1:
            return bool(self.take(1)[0])
        if t == 3:
            return ("n", self.take(8))
        if t == 4:
            return self.string()
        raise ValueError("constant type %d" % t)

    def func(self):
        f = Func()
        f.line, f.last = self.u32(), self.u32()
        f.params, f.vararg, f.stack = self.take(3)
        f.code = self.words()
        f.k = [self.const() for _ in range(self.u32())]
        f.protos = [self.func() for _ in range(self.u32())]
        f.upvals = [self.take(2) for _ in range(self.u32())]
        f.source = self.string()
        f.lines = self.words()
        f.locals = [(self.string(), self.u32(), self.u32()) for _ in range(self.u32())]
        f.upnames = [self.string() for _ in range(self.u32())]
        return f


def loads(data):
    r = Reader(data)
    if r.take(18) != HEADER:
        raise ValueError("not the expected Lua 5.2 bytecode")
    f = r.func()
    if r.o != len(data):
        raise ValueError("trailing data")
    return f


def _u(n):
    return struct.pack("<I", n)


def _s(s):
    return _u(0) if s is None else _u(len(s) + 1) + s + b"\0"


def _k(c):
    if c is None:
        return b"\0"
    if isinstance(c, bool):
        return bytes((1, c))
    if isinstance(c, tuple):
        return b"\3" + c[1]
    return b"\4" + _s(c)


def _f(f):
    words = lambda w: _u(len(w)) + struct.pack("<%dI" % len(w), *w)
    many = lambda xs, g: _u(len(xs)) + b"".join(map(g, xs))
    return (_u(f.line) + _u(f.last) + bytes((f.params, f.vararg, f.stack)) + words(f.code)
            + many(f.k, _k) + many(f.protos, _f) + many(f.upvals, bytes) + _s(f.source) + words(f.lines)
            + many(f.locals, lambda l: _s(l[0]) + _u(l[1]) + _u(l[2])) + many(f.upnames, _s))


def dumps(f):
    return HEADER + _f(f)


def walk(f, path="0"):
    yield path, f
    for i, p in enumerate(f.protos):
        yield from walk(p, "%s.%d" % (path, i))


def show(c):
    if isinstance(c, tuple):
        return "%g" % struct.unpack("<d", c[1])
    return repr(c.decode("utf-8", "replace")) if isinstance(c, bytes) else str(c)


def decode(w):
    return OPS[w & 63], w >> 6 & 255, w >> 23, w >> 14 & 511, w >> 14


def disassemble(f):
    out = []
    for path, p in walk(f):
        out.append("\nfunction %s lines %d-%d params %d upvalues %s" % (
            path, p.line, p.last, p.params, [n and n.decode() for n in p.upnames]))
        for i, w in enumerate(p.code):
            op, a, b, c, bx = decode(w)
            rk = lambda x: show(p.k[x - 256]) if x >= 256 else "r%d" % x
            if op == "LOADK":
                t = "r%d %s" % (a, show(p.k[bx]))
            elif op in ABX:
                t = "r%d %d" % (a, bx)
            elif op in ASBX:
                t = "r%d ->%d" % (a, i + 1 + bx - 131071)
            elif op == "GETTABUP":
                t = "r%d up%d[%s]" % (a, b, rk(c))
            elif op in ("GETTABLE", "SELF"):
                t = "r%d r%d[%s]" % (a, b, rk(c))
            elif op in ("SETTABLE", "SETTABUP"):
                t = "%s%d[%s] = %s" % ("up" if op == "SETTABUP" else "r", a, rk(b), rk(c))
            elif op in ("ADD", "SUB", "MUL", "DIV", "MOD", "POW", "EQ", "LT", "LE"):
                t = "%d %s %s" % (a, rk(b), rk(c))
            else:
                t = "%d %d %d" % (a, b, c)
            out.append("%5d [%d] %-9s %s" % (i, p.lines[i] if p.lines else 0, op, t))
    return "\n".join(out)


def scripts(root):
    for d, _, names in os.walk(root):
        for n in sorted(names):
            if n.endswith(".lua"):
                yield os.path.join(d, n)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    cmd, path = sys.argv[1:3]
    if cmd == "dis":
        print(disassemble(loads(open(path, "rb").read())))
        return
    good = bad = 0
    for p in scripts(path):
        data = open(p, "rb").read()
        try:
            same = dumps(loads(data)) == data
        except ValueError as e:
            same = False
            print("ERROR", p, e)
        good, bad = good + same, bad + (not same)
        if not same:
            print("DIFFERENT", p)
    print("%d byte-identical, %d failed" % (good, bad))
    sys.exit(bool(bad) or not good)


if __name__ == "__main__":
    main()
