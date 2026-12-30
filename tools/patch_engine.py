"""Engine changes English text needs. Usage: patch_engine.py <scripts dir> <out scripts dir>

drama/event.lua: TextReplace turns 0-9 into full-width digits. Those take 3 bytes, so the
letter-by-letter reveal could cut one in half inside an English line. Keep plain digits.

Most Japanese messages fill only the first line of the text box. TextReplace is always the last
argument there, so when its text contains a newline it now returns both halves, and the second
one reaches the empty second line.

drama/object/map_select/map_icon.lua: the town map draws place names with letters 16 px wide, made
for up to six Japanese characters. Use narrower letters, so English names stay on one line.
"""
import os, struct, sys
import luac52 as L


def split_lines(p):
    """Replace the final "return text" with: a, b = string.match(text, ...); if a then return a, b end; return text"""
    op = {name: i for i, name in enumerate(L.OPS)}
    abc = lambda o, a, b, c: op[o] | a << 6 | c << 14 | b << 23
    if [L.decode(w)[:3] for w in p.code[-2:]] != [("RETURN", 1, 2), ("RETURN", 0, 1)]:
        sys.exit("TextReplace does not end as expected")
    const = {}
    for s in (b"string", b"match", b"^([^\n]*)\n(.*)$"):
        if s not in p.k:
            p.k.append(s)
        const[s] = p.k.index(s)
    string, match, pattern = const.values()
    env = next(L.decode(w)[2] for w in p.code if L.decode(w)[0] == "GETTABUP")
    new = [abc("GETTABUP", 2, env, 256 + string), abc("GETTABLE", 2, 2, 256 + match), abc("MOVE", 3, 1, 0),
           op["LOADK"] | 4 << 6 | pattern << 14, abc("CALL", 2, 3, 3), abc("TEST", 2, 0, 0),
           op["JMP"] | (131071 + 1) << 14, abc("RETURN", 2, 3, 0)]
    p.code[-2:-2] = new
    p.lines[-2:-2] = [p.lines[-2]] * len(new)
    p.stack = max(p.stack, 6)


root, out = sys.argv[1:3]
f, n = L.loads(open(os.path.join(root, "drama/event.lua"), "rb").read()), 0
for _, p in L.walk(f):
    wide = {chr(0xFF10 + d).encode(): str(d).encode() for d in range(10)}
    if all(w in p.k for w in wide):
        p.k = [wide.get(k, k) if isinstance(k, bytes) else k for k in p.k]
        split_lines(p)
        n += 1
if n != 1:
    sys.exit("expected one TextReplace function, found %d" % n)
os.makedirs(os.path.join(out, "drama"), exist_ok=True)
open(os.path.join(out, "drama/event.lua"), "wb").write(L.dumps(f))
print("drama/event.lua: digits stay ASCII")

rel, n = "drama/object/map_select/map_icon.lua", 0
f = L.loads(open(os.path.join(root, rel), "rb").read())
for _, p in L.walk(f):
    for pc, w in enumerate(p.code[:-1]):
        op, _, _, c, _ = L.decode(w)
        if op == "SELF" and c >= 256 and p.k[c - 256] == b"SetFontSize":
            width = p.code[pc + 1]
            if L.decode(width)[0] != "LOADK" or p.k[width >> 14] != ("n", struct.pack("<d", 16)):
                sys.exit("unexpected font size in " + rel)
            p.k.append(("n", struct.pack("<d", 11)))
            p.code[pc + 1] = width & 0x3FFF | (len(p.k) - 1) << 14
            n += 1
if n != 1:
    sys.exit("expected one font size in %s, found %d" % (rel, n))
os.makedirs(os.path.dirname(os.path.join(out, rel)), exist_ok=True)
open(os.path.join(out, rel), "wb").write(L.dumps(f))
print(rel + ": narrower place names")
