"""Check a built patch against the original game: check.py <romfs> <out dir>

Everything except text must be unchanged, no Japanese may be left, and all story text must fit.
"""
import os, sys
import luac52 as L, menus, story
from bcfnt import Font
from textio import JP

root, out = sys.argv[1] + "/scripts", sys.argv[2] + "/romfs/scripts"
sys.stdout.reconfigure(encoding="utf-8")
font, bad, n, msgs = Font(sys.argv[1] + "/fonts/default.bcfnt"), [], 0, 0
names = set(story.NAMES.values())
for path in L.scripts(root):
    rel = os.path.relpath(path, root).replace("\\", "/")
    dest = os.path.join(out, rel)
    a = L.loads(open(path, "rb").read())
    if not os.path.exists(dest):
        if any(isinstance(k, bytes) and JP.search(k.decode("utf-8", "replace")) and k.decode() not in menus.KEEP
               for _, p in L.walk(a) for k in p.k):
            bad.append(rel + ": has Japanese text but is not in the patch")
        continue
    n += 1
    b = L.loads(open(dest, "rb").read())
    fa, fb = dict(L.walk(a)), dict(L.walk(b))
    if fa.keys() != fb.keys():
        bad.append(rel + ": functions differ")
        continue
    for q in fa:
        x, y = fa[q], fb[q]
        if rel not in ("drama/event.lua", "drama/object/map_select/map_icon.lua"):
            if len(x.code) != len(y.code):
                bad.append("%s %s: code length differs" % (rel, q))
            for pc, (u, v) in enumerate(zip(x.code, y.code)):
                if u != v and not (L.decode(u)[:2] == L.decode(v)[:2] and L.decode(u)[0] == "LOADK"):
                    bad.append("%s %s:%d instruction changed" % (rel, q, pc))
        used = [L.decode(w) for w in y.code]
        for op, _, _, _, bx in used:
            if op == "LOADK" and isinstance(y.k[bx], bytes):
                s = y.k[bx].decode("utf-8", "replace")
                if JP.search(s) and s not in menus.KEEP:
                    bad.append("%s %s: Japanese left: %s" % (rel, q, s))
    if "scenario_data" not in rel:
        continue
    for (_, _, _, _, ja), (_, _, who, pcs, en) in zip(story.messages(a), story.messages(b)):
        msgs += 1
        if who == "CHOICE":
            ok = len(en[0]) <= story.CHOICE[0] and font.measure(en[0], 16) <= story.CHOICE[1]
        else:
            lines = en[0].split("\n") if len(en) == 1 else en
            ok = who in names and len(lines) <= 2 and all(
                len(s) <= lim[0] and font.measure(s, 16) <= lim[1] for s, lim in zip(lines, story.LINE))
        if not ok or not all(s.isascii() for s in en) or "|" in "".join(en):
            bad.append("%s: does not fit: %s %s" % (rel, who, en))
        for token in ("\\[CARD]", "\\[DAY]", "\\[ACTION]"):
            if "".join(ja).count(token) != "".join(en).count(token):
                bad.append("%s: %s differs: %s" % (rel, token, en))
print("\n".join(bad))
print("%d patched scripts, %d story messages checked, %d problems" % (n, msgs, len(bad)))
sys.exit(bool(bad))
