"""Translate everything outside the story: menus, cards, characters, maps, tutorial, messages.

  menus.py dump  <scripts dir> <out.txt>              number every unique text
  menus.py merge <scripts dir> <numbered.txt> ...     add "number English" lines to translation/menus.tsv
  menus.py build <scripts dir> <out scripts dir>      reads scripts already in the out dir if present

The game's own code draws these texts, so the size of each box is not known. A translation may
therefore not be wider, longer or have more lines than the longest Japanese text in the same slot.
Texts of several lines are wrapped here. A leading "!" skips the width check for a text that was
looked at in the game.
"""
import hashlib, os, re, sys
import luac52 as L
from bcfnt import Font
from textio import JP

HERE = os.path.dirname(os.path.abspath(__file__))
TSV = os.path.join(HERE, "translation", "menus.tsv")
FONT = os.path.join(HERE, "extracted/romfs/fonts/default.bcfnt")
# The background id means "current location"; the others are TextReplace's digit table.
KEEP = set("０１２３４５６７８９") | {"現在地"}


def key(ja):
    return hashlib.sha1(ja.encode()).hexdigest()[:12]


# Longest text (in characters, line breaks included) each box holds, measured in the running game.
CHARS = {"string_table/string_table.lua": 80, "database/card": 64}


def constants(root):
    """Yield (script, file, function, constant index, text, slot) for every translatable constant."""
    for base, dirs, names in os.walk(root):
        dirs.sort()
        for n in sorted(names):
            path = os.path.join(base, n)
            rel = os.path.relpath(path, root).replace("\\", "/")
            if not n.endswith(".lua") or "scenario_data" in rel:
                continue
            f = L.loads(open(path, "rb").read())
            for _, p in L.walk(f):
                slot = {}
                for pc, w in enumerate(p.code):
                    op, a, b, c, bx = L.decode(w)
                    if op == "SETTABLE" and b >= 256 and c >= 256:
                        slot[c - 256] = p.k[b - 256]
                    elif op == "LOADK":
                        nxt = L.decode(p.code[pc + 1])
                        named = nxt[0] == "SETTABLE" and nxt[3] == a and nxt[2] >= 256
                        slot.setdefault(bx, p.k[nxt[2] - 256] if named else b"list")
                for i, s in enumerate(p.k):
                    if isinstance(s, bytes) and JP.search(s.decode("utf-8", "replace")) and s.decode() not in KEEP:
                        top = "/".join(rel.split("/")[:2]) if rel.startswith("database") else rel
                        field = slot.get(i, b"list")
                        ja = s.decode()
                        yield rel, f, p, i, ja, (top, field.decode() if isinstance(field, bytes) else "list", "\n" in ja)


def index(root):
    """Return [(text, slots)] and the largest (width, lines, bytes) of each slot."""
    font, rows, size = Font(FONT), {}, {}
    for _, _, _, _, ja, slot in constants(root):
        rows.setdefault(ja, [])
        if slot not in rows[ja]:
            rows[ja].append(slot)
        w = max(font.measure(l, 16) for l in ja.split("\n"))
        new = w, ja.rstrip("\n").count("\n") + 1, len(ja.encode())
        size[slot] = tuple(map(max, size.get(slot, (0, 0, 0)), new))
    return list(rows.items()), size, font


def load():
    if not os.path.exists(TSV):
        return {}
    return dict(l.rstrip("\n").split("\t") for l in open(TSV, encoding="utf-8"))


def fit(en, slot, size, font):
    """Return the text as the game gets it, or None if it does not fit."""
    (width, lines, size), multi = size[slot], slot[2]
    chars = CHARS.get(slot[0], 999) if multi else 999
    if en.startswith("!"):
        return en[1:].replace("|", "\n")
    out = []
    for part in en.split("|"):
        line = ""
        for word in part.split():
            if line and font.measure(line + " " + word, 16) > width:
                out.append(line)
                line = word
            else:
                line = (line + " " + word).strip()
        out.append(line)
    text = "\n".join(out)
    ok = len(out) <= lines and len(text) <= min(size, chars) and all(font.measure(l, 16) <= width for l in out)
    return text if ok and (multi or len(out) == 1) else None


def dump(root, out):
    rows, size, _ = index(root)
    with open(out, "w", encoding="utf-8") as h:
        last = None
        for n, (ja, (slot, *_)) in enumerate(rows):
            if slot != last:
                h.write("# %s %s %s\n" % (slot[0], slot[1], size[slot]))
                last = slot
            h.write("%d %s\n" % (n, ja.replace("\n", "|")))
    print(len(rows), "unique texts")


def merge(root, *files):
    rows, size, font = index(root)
    have, bad = load(), []
    for path in files:
        for line in open(path, encoding="utf-8"):
            m = re.fullmatch(r"(\d+) (.+?)\s*", line)
            if not m or int(m[1]) >= len(rows):
                if line.strip():
                    bad.append("unreadable: " + line.strip())
                continue
            ja, slots = rows[int(m[1])]
            tight = [size[s] for s in slots if fit(m[2], s, size, font) is None]
            if not m[2].isascii() or ja.count("%d") != m[2].count("%d"):
                bad.append("%s not ASCII or %%d lost: %s" % (m[1], m[2]))
            elif tight:
                bad.append("%s does not fit %s: %s" % (m[1], tight[0], m[2]))
            else:
                have[key(ja)] = m[2]
    with open(TSV, "w", encoding="utf-8", newline="\n") as h:
        h.writelines("%s\t%s\n" % (key(ja), have[key(ja)]) for ja, _ in rows if key(ja) in have)
    print("\n".join(bad))
    left = [n for n, (ja, _) in enumerate(rows) if key(ja) not in have]
    print("%d of %d translated; first missing: %s" % (len(rows) - len(left), len(rows), left[:12]))


def build(root, out):
    _, size, font = index(root)
    en, files, done, missing = load(), {}, 0, 0
    for rel, _, _, _, _, _ in constants(root):
        files[rel] = None
    for rel in files:
        src = os.path.join(out, rel)
        if not os.path.exists(src):
            src = os.path.join(root, rel)
        files[rel] = L.loads(open(src, "rb").read())
    walks = {rel: {path: p for path, p in L.walk(f)} for rel, f in files.items()}
    for rel, f, p, i, ja, slot in constants(root):
        path = next(q for q, x in L.walk(f) if x is p)
        text = en.get(key(ja))
        if text is None:
            missing += 1
            continue
        target = walks[rel][path].k
        assert target[i] == ja.encode(), "%s: the patched script differs at %s" % (rel, i)
        target[i] = fit(text, slot, size, font).encode()
        done += 1
    for rel, f in files.items():
        dest = os.path.join(out, rel)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = L.dumps(f)
        L.loads(data)
        open(dest, "wb").write(data)
    print("%d texts in %d scripts in English, %d still Japanese" % (done, len(files), missing))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"dump": dump, "merge": merge, "build": build}[sys.argv[1]](*sys.argv[2:])
