"""Extract translatable text from the game's scripts and insert translations.

  textio.py extract <scripts dir> <script path> <out.json>
  textio.py insert  <scripts dir> <in.json> <out scripts dir> <font.bcfnt>

Every text has an id (function path : instruction), so the same Japanese text can be
translated differently in two places. Insert refuses text the game cannot display.
"""
import json, os, re, sys
import luac52 as L
from bcfnt import Font

JP = re.compile("[\u3000-\u30ff\u4e00-\u9fff\uff00-\uffef]")
# (bytes, pixels). Story lines reveal 3 bytes per step for at most 21 steps. Pixel widths are the
# text panes in layout_story/talk_window.arc and talk_choice_frame.arc; wider text wraps and overlaps.
LIMITS = {"speaker": (24, 151), "line1": (63, 350), "line2": (63, 330), "choice": (54, 243), "other": (None, None)}
KINDS = {"SetMessage": "line1", "SetChoicese": "choice"}


def texts(f):
    """Yield (id, kind, message number, function, pc, constant index)."""
    n = 0
    for path, p in L.walk(f):
        kind, first = "other", False
        for pc, w in enumerate(p.code):
            op, a, b, c, bx = L.decode(w)
            if op == "SELF" and c >= 256 and isinstance(p.k[c - 256], bytes):
                name = p.k[c - 256].decode()
                if name in KINDS:
                    kind, first, n = KINDS[name], name == "SetMessage", n + 1
                elif name != "TextReplace":
                    kind = "other"
            elif op == "LOADK" and isinstance(p.k[bx], bytes):
                s = p.k[bx].decode("utf-8", "replace")
                k = "speaker" if first else kind
                if kind == "line1" and not first:
                    kind = "line2"
                first = False
                if k != "other" or JP.search(s):
                    yield "%s:%d" % (path, pc), k, n, p, pc, bx
            elif op in ("SETTABLE", "SETTABUP", "EQ") :
                for x in (b, c):
                    if x >= 256 and isinstance(p.k[x - 256], bytes) and JP.search(p.k[x - 256].decode("utf-8", "replace")):
                        yield "%s:%d" % (path, pc), "other", n, p, pc, x - 256


def problems(kind, text, font):
    size, width = LIMITS[kind]
    out = []
    if not text.isascii() or not text.isprintable():
        out.append("must be plain ASCII")
    if size and len(text.encode()) > size:
        out.append("%d bytes, limit %d" % (len(text.encode()), size))
    if width and font.measure(text, 16) > width:
        out.append("%d px wide, limit %d" % (font.measure(text, 16), width))
    return out


def extract(root, script, out):
    f = L.loads(open(os.path.join(root, script), "rb").read())
    rows = [dict(id=i, message=n, kind=k, ja=p.k[x].decode(), en="") for i, k, n, p, pc, x in texts(f)]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as h:
        json.dump(dict(script=script, texts=rows), h, ensure_ascii=False, indent=1)
    print(script, len(rows), "texts")


def insert(root, src, out, fontfile):
    doc = json.load(open(src, encoding="utf-8"))
    f, font = L.loads(open(os.path.join(root, doc["script"]), "rb").read()), Font(fontfile)
    rows, errors, warned, done = {r["id"]: r for r in doc["texts"]}, [], 0, {}
    found = list(texts(f))
    for i in rows.keys() - {t[0] for t in found}:
        errors.append("%s: no such text in the script" % i)
    for i, kind, _, p, pc, x in found:
        r = rows.get(i)
        if not r or not r["en"]:
            warned += 1
            continue
        orig = done.setdefault((id(p), x), [p.k[x], None])
        if orig[0].decode() != r["ja"]:
            errors.append("%s: the Japanese text does not match the script" % i)
            continue
        errors += ["%s: %s: %r" % (i, e, r["en"]) for e in problems(kind, r["en"], font)]
        en = r["en"].encode()
        if L.decode(p.code[pc])[0] != "LOADK":
            errors.append("%s: used outside plain text, needs a manual decision" % i)
        else:
            if en not in p.k:
                p.k.append(en)
            p.code[pc] = p.code[pc] & 0x3FFF | p.k.index(en) << 14
    if errors:
        sys.exit("\n".join(errors))
    dest = os.path.join(out, doc["script"])
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    data = L.dumps(f)
    L.loads(data)
    open(dest, "wb").write(data)
    print(dest, len(found) - warned, "translated,", warned, "left in Japanese")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    {"extract": extract, "insert": insert}[sys.argv[1]](*sys.argv[2:])
