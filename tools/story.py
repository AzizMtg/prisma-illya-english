"""Translate the story as whole messages.

  story.py dump  <scripts dir> <work dir>             number every unique message, in batches to read
  story.py merge <scripts dir> <numbered.txt> ...     add "number English" lines to translation/story.tsv
  story.py build <scripts dir> <out scripts dir> <font.bcfnt>

translation/story.tsv holds only a hash of each Japanese message and its English text.
A message is written as one text; it is wrapped here to the two lines of the text box.
Use " | " to force the line break.
"""
import hashlib, os, re, sys
import luac52 as L
from bcfnt import Font

HERE = os.path.dirname(os.path.abspath(__file__))
TSV = os.path.join(HERE, "translation", "story.tsv")
SCENES = "drama/scenarios/scenario_data"
NAMES = {"イリヤ": "Illya", "美遊": "Miyu", "凛": "Rin", "ルヴィア": "Luvia", "ルビー": "Ruby", "サファイア": "Sapphire",
         "イリヤ／美遊": "Illya & Miyu", "凛／ルヴィア": "Rin & Luvia", "ルビー／サファイア": "Ruby & Sapphire",
         "士郎": "Shirou", "": ""}
# The original names the wrong speaker here: Ruby talks to Illya in this line.
SPEAKER = {"4cdaddaa7158": "Ruby"}
LINE, CHOICE = ((63, 350), (63, 330)), (54, 243)


def key(speaker, *lines):
    return hashlib.sha1("\0".join((speaker,) + lines).encode()).hexdigest()[:12]


def messages(f):
    """Yield (function, pc of the speaker or None, speaker, [pcs of text], [Japanese texts])."""
    for _, p in L.walk(f):
        for pc, w in enumerate(p.code):
            op, a, _, c, _ = L.decode(w)
            name = p.k[c - 256] if op == "SELF" and c >= 256 else None
            if name not in (b"SetMessage", b"SetChoicese"):
                continue
            pcs, j = [], pc + 1
            while L.decode(p.code[j])[:2] != ("CALL", a):
                if L.OPS[p.code[j] & 63] == "LOADK":
                    pcs.append(j)
                j += 1
            t = [p.k[p.code[i] >> 14].decode() for i in pcs]
            if name == b"SetMessage":
                yield p, pcs[0], t[0], pcs[1:], t[1:]
            else:
                for i, s in zip(pcs, t):
                    yield p, None, "CHOICE", [i], [s]


def scenes(root):
    for path in L.scripts(os.path.join(root, SCENES)):
        yield os.path.basename(path), L.loads(open(path, "rb").read())


def index(root):
    seen, rows = set(), []
    for scene, f in scenes(root):
        for _, _, who, _, ja in messages(f):
            k = key(who, *ja)
            if k not in seen:
                seen.add(k)
                rows.append((k, scene, who, ja))
    return rows


def load():
    if not os.path.exists(TSV):
        return {}
    return dict(l.rstrip("\n").split("\t") for l in open(TSV, encoding="utf-8"))


def wrap(text, font, count=2):
    """Split into lines that fit, or None. One line if possible, otherwise the most even split."""
    ok = lambda s, lim: len(s) <= lim[0] and font.measure(s, 16) <= lim[1]
    if " | " in text:
        parts = text.split(" | ")
        return parts if len(parts) == 2 and all(map(ok, parts, LINE)) else None
    if ok(text, LINE[0]):
        return [text]
    words = text.split(" ")
    splits = [(" ".join(words[:i]), " ".join(words[i:])) for i in range(1, len(words))]
    splits = [s for s in splits if ok(s[0], LINE[0]) and ok(s[1], LINE[1])]
    # Prefer a fuller first line, which reads naturally, unless it leaves a lone word.
    return list(max(splits, key=lambda s: (" " in s[1], len(s[0])))) if splits else None


def dump(root, work, size="450"):
    os.makedirs(work, exist_ok=True)
    rows, last, out = index(root), None, []
    for n, (k, scene, who, ja) in enumerate(rows):
        if scene != last:
            out.append((n, "# " + scene[:-4]))
            last = scene
        out.append((n, "%d %s: %s" % (n, who, "/".join(ja))))
    for b in range(0, len(rows), int(size)):
        with open(os.path.join(work, "%02d.txt" % (b // int(size))), "w", encoding="utf-8") as h:
            h.write("\n".join(t for n, t in out if b <= n < b + int(size)) + "\n")
    print(len(rows), "unique messages")


def merge(root, *files):
    rows, have, bad = index(root), load(), []
    font = Font(os.path.join(HERE, "extracted/romfs/fonts/default.bcfnt"))
    for path in files:
        for line in open(path, encoding="utf-8"):
            if not line.strip() or line[0] == "#":
                continue
            m = re.fullmatch(r"(\d+) (.+?)\s*", line)
            if not m or int(m[1]) >= len(rows):
                bad.append("unreadable: " + line.strip())
                continue
            n, en = int(m[1]), m[2]
            k, _, who, ja = rows[n]
            if not en.isascii():
                bad.append("%d not ASCII: %s" % (n, en))
            elif who == "CHOICE" and (len(en) > CHOICE[0] or font.measure(en, 16) > CHOICE[1]):
                bad.append("%d choice too long: %s" % (n, en))
            elif who != "CHOICE" and not wrap(en, font):
                bad.append("%d too long (%d px): %s" % (n, font.measure(en, 16), en))
            else:
                have[k] = en
    with open(TSV, "w", encoding="utf-8", newline="\n") as h:
        h.writelines("%s\t%s\n" % (r[0], have[r[0]]) for r in rows if r[0] in have)
    print("\n".join(bad))
    left = [n for n, r in enumerate(rows) if r[0] not in have]
    print("%d of %d translated; first missing: %s" % (len(rows) - len(left), len(rows), left[:12]))


def build(root, out, fontfile):
    en, font, done, missing = load(), Font(fontfile), 0, 0
    for scene, f in scenes(root):
        for p, who_pc, who, pcs, ja in messages(f):
            k = key(who, *ja)
            text = en.get(k)
            if text is None:
                missing += 1
                continue
            put = [(pcs[0], text)] if who == "CHOICE" else [(who_pc, SPEAKER.get(k, NAMES[who]))]
            if who != "CHOICE":
                lines = wrap(text, font)
                if len(pcs) == 1:
                    lines = ["\n".join(lines)]      # TextReplace splits this, see patch_engine.py
                put += list(zip(pcs, lines + [""]))
            for pc, s in put:
                s = s.encode()
                if s not in p.k:
                    p.k.append(s)
                p.code[pc] = p.code[pc] & 0x3FFF | p.k.index(s) << 14
            done += 1
        dest = os.path.join(out, SCENES, scene)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        data = L.dumps(f)
        L.loads(data)
        open(dest, "wb").write(data)
    print("%d messages in English, %d still Japanese" % (done, missing))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    {"dump": dump, "merge": merge, "build": build}[sys.argv[1]](*sys.argv[2:])
