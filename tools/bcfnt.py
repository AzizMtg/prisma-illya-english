"""Read glyph advance widths from a 3DS .bcfnt font."""
import struct


class Font:
    def __init__(self, path):
        b = open(path, "rb").read()
        if b[:4] not in (b"CFNT", b"CFNU"):
            raise ValueError("not a bcfnt font")
        f = b.index(b"FINF")
        self.default = b[f + 0x0E]
        tglp, cwdh, cmap = struct.unpack_from("<III", b, f + 0x10)
        self.height, self.width, _ = b[f + 0x1C], b[f + 0x1D], b[f + 0x1E]
        self.adv, self.map = {}, {}
        while cwdh:
            first, last, nxt = struct.unpack_from("<HHI", b, cwdh)
            for i in range(first, last + 1):
                self.adv[i] = b[cwdh + 8 + 3 * (i - first) + 2]
            cwdh = nxt
        while cmap:
            lo, hi, kind, _, nxt = struct.unpack_from("<HHHHI", b, cmap)
            d = cmap + 12
            if kind == 0:
                base = struct.unpack_from("<H", b, d)[0]
                pairs = ((c, base + c - lo) for c in range(lo, hi + 1))
            elif kind == 1:
                pairs = ((c, struct.unpack_from("<H", b, d + 2 * (c - lo))[0]) for c in range(lo, hi + 1))
            else:
                n = struct.unpack_from("<H", b, d)[0]
                pairs = (struct.unpack_from("<HH", b, d + 2 + 4 * i) for i in range(n))
            self.map.update((c, g) for c, g in pairs if g != 0xFFFF)
            cmap = nxt

    def measure(self, text, size):
        """Width in pixels when the font is drawn at the given character width."""
        return sum(self.adv.get(self.map.get(ord(c), -1), self.default) for c in text) * size / self.width
