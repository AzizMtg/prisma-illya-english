"""Translate the few texts built into the program: patch_code.py <decompressed .code> <out code.ips>

The result is an IPS patch, which Luma3DS and Azahar apply to the game's code when it starts.
A new text takes the place of the old one, so it may not be longer than that and the empty bytes after it.
"""
import sys

U16, U8 = "utf-16le", "utf-8"
# (offset, encoding, original text, English)
TEXTS = [
    (0x1C3F68, U16, "\u30c7\u30fc\u30bf%d", "No.%d"),
    (0x1C584C, U8, "\u7121\u3057", "None"),
    (0x1E025C, U16, "\u521d\u671f\u5316\u4e2d\u3067\u3059\u30fb", "Setup."),
    (0x1E026C, U16, "\u521d\u671f\u5316\u4e2d\u3067\u3059\u30fb\u30fb", "Setup.."),
    (0x1E0280, U16, "\u521d\u671f\u5316\u4e2d\u3067\u3059\u30fb\u30fb\u30fb", "Setup..."),
    (0x1E0530, U16, "\u521d\u671f\u5316\u4e2d\u3067\u3059", "Setup."),
    (0x26A9E4, U16, "%d\u65e5\u76ee\u3000\u6b8b\u308a\u56de\u6570\u3000%d", "Day%d Left %d"),
    (0x26AA00, U16, "\u30d7\u30ec\u30a4\u6642\u9593%02d:%02d:%02d", "Time %02d:%02d:%02d"),
    (0x26AB34, U16, "\u30c7\u30fc\u30bf\u3092\u521d\u671f\u5316\u3057\u307e\u3059\u304b\uff1f", "Reset data?"),
    (0x26AB50, U16, "\u672c\u5f53\u306b\u521d\u671f\u5316\u3057\u307e\u3059\u304b\uff1f", "Confirm?"),
    (0x26AB68, U16, "\u521d\u671f\u5316\u304c\u5b8c\u4e86\u3057\u307e\u3057\u305f", "Reset done"),
]

code, out = open(sys.argv[1], "rb").read(), b"PATCH"
for at, enc, old, new in TEXTS:
    old, new, end = old.encode(enc), new.encode(enc), "\0".encode(enc)
    if code[at:at + len(old) + len(end)] != old + end:
        sys.exit("unexpected program version: text at %#x differs" % at)
    room = len(old)
    while not any(code[at + room:at + room + 2 * len(end)]) and room < len(old) + 2:
        room += len(end)
    if len(new) > room:
        sys.exit("too long: %r" % new)
    new = new.ljust(len(old), b"\0")
    out += at.to_bytes(3, "big") + len(new).to_bytes(2, "big") + new
open(sys.argv[2], "wb").write(out + b"EOF")
print("code.ips: %d built-in texts" % len(TEXTS))
