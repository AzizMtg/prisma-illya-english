"""Make the one-page patcher for players: make_patcher.py <extracted> <build> <out.html> [version]

The page holds only the differences between the game and the English version, never a whole game file.
"""
import base64, hashlib, json, os, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "00040000000FA700"
K = 12                                      # shortest piece worth copying from the original


def number(n):
    out = bytearray()
    while True:
        out.append(n & 127 | (128 if n > 127 else 0))
        n >>= 7
        if not n:
            return bytes(out)


def same(a, i, b, j):
    """How many bytes are equal from a[i] and b[j] on."""
    n, step = 0, 4096
    while step:
        if i + n + step <= len(a) and a[i + n:i + n + step] == b[j + n:j + n + step]:
            n += step
        else:
            step //= 2
    return n


def delta(old, new):
    """Repeated (new byte count, new bytes, copied byte count, position in the old file)."""
    at = {}
    for i in range(len(old) - K, -1, -1):
        at[old[i:i + K]] = i
    out, start, j, last = [], 0, 0, 0
    while j < len(new):
        # Prefer to go on at the same distance as before: the files mostly keep their order.
        for i in (j + last, at.get(new[j:j + K], -1)):
            if i >= 0 and old[i:i + K] == new[j:j + K] and len(new) - j >= K:
                n = same(old, i, new, j)
                out += [number(j - start), new[start:j], number(n), number(i)]
                j += n
                start, last = j, i + n - j
                break
        else:
            j += 1
    if start < j:
        out += [number(j - start), new[start:j], number(0), number(0)]
    return b"".join(out)


def main():
    game, build, dest = sys.argv[1:4]
    version = sys.argv[4] if len(sys.argv) > 4 else "test"
    root, files, ops = build + "/romfs", [], []
    for d, _, names in sorted(os.walk(root)):
        for n in sorted(names):
            path = os.path.relpath(os.path.join(d, n), root).replace("\\", "/")
            old, new = (open(p, "rb").read() for p in (os.path.join(game, "romfs", path), os.path.join(d, n)))
            ops.append(delta(old, new))
            files.append([path, len(old), zlib.crc32(old), len(new), zlib.crc32(new), len(ops[-1])])
    code = hashlib.sha256(open(game + "/exefs/code.bin", "rb").read()).hexdigest()
    ips = base64.b64encode(open(build + "/code.ips", "rb").read()).decode()
    raw = b"".join(ops)
    page = open(HERE + "/patcher/page.html", encoding="utf-8").read()
    for name, text in (("VERSION", version), ("TITLE", TITLE), ("OPS", base64.b64encode(zlib.compress(raw, 9)).decode()),
                       ("PATCH", json.dumps(dict(title=TITLE, code=code, ips=ips, files=files), separators=(",", ":"))),
                       ("SCRIPT", open(HERE + "/patcher/patcher.js", encoding="utf-8").read())):
        page = page.replace("@%s@" % name, text)
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    open(dest, "w", encoding="utf-8", newline="\n").write(page)
    print("%d files, %.1f KB of differences, page %.2f MB" % (len(files), len(raw) / 1024, os.path.getsize(dest) / 2**20))


if __name__ == "__main__":
    main()
