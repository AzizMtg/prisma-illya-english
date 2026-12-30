"""Draw the English lettering into the game's images: images.py <romfs> <out dir> [preview.png]

Only the text is redrawn; frames, icons and pictures stay as they are in your own copy of the game.
"""
import os, struct, sys
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import bclim

HERE = os.path.dirname(os.path.abspath(__file__))
S = 8                                       # letters are drawn 8 times larger, then reduced
WHITE, INK = (255, 255, 255), (51, 34, 34)


def shape(size, text, px, at, weight="ExtraBold", align="c", fit=None):
    """Coverage of the text, S times larger. at = (x, y of the middle of a capital); fit = largest width."""
    font = ImageFont.truetype(os.path.join(HERE, "fonts/MPLUSRounded1c-%s-ascii.ttf" % weight), px * S)
    w, cap = int(font.getlength(text)) + 1, -font.getbbox("H", anchor="ls")[1]
    pad = px * S
    im = Image.new("L", (w + 2 * pad, cap + 2 * pad))
    ImageDraw.Draw(im).text((pad, pad + cap), text, 255, font, anchor="ls")
    if fit and w > fit * S:
        if w > fit * S * 1.3:
            raise ValueError("too long: " + text)
        im = im.resize((im.width * fit * S // w, im.height), Image.LANCZOS)
        pad, w = pad * fit * S // w, fit * S
    x = at[0] * S - pad - {"l": 0, "c": w / 2, "r": w}[align]
    out = Image.new("L", (size[0] * S, size[1] * S))
    out.paste(im, (round(x), round(at[1] * S - px * S - cap / 2)))
    return np.asarray(out)


def grow(mask, r):
    n = int(2 * r * S) | 1
    return cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n)))


def small(mask):
    m = mask.astype(np.float32) / 255
    return cv2.resize(m, (m.shape[1] // S, m.shape[0] // S), interpolation=cv2.INTER_AREA)


def over(img, cover, color):
    """Put a colour (or an image) on img where cover is 1."""
    a = cover[..., None] if cover.ndim == 2 else cover
    old = img[..., 3:] / 255
    new = a + old * (1 - a)
    rgb = (np.asarray(color, np.float32) * a + img[..., :3] * old * (1 - a)) / np.maximum(new, 1e-6)
    return np.concatenate([np.where(new > 0, rgb, 0), new * 255], 2).astype(np.float32)


def letters(img, text, px, at, fill=WHITE, edge=None, width=1, halo=None, soft=2, **kw):
    size = img.shape[1], img.shape[0]
    m = shape(size, text, px, at, **kw)
    if halo is not None:
        img = over(img, np.clip(1.6 * small(cv2.GaussianBlur(grow(m, width + soft * .6), (0, 0), soft * S / 2)), 0, 1), halo)
    if edge is not None:
        img = over(img, small(grow(m, width)), edge)
    return over(img, small(m), fill)


# ---- one function per kind of image: takes the original pixels, returns the new ones ----

def label(text, px=11, x=None, y=7, edge=INK, fill=WHITE, align="c", **kw):
    def f(img):
        w = img.shape[1]
        at = w / 2 if x is None else x
        return letters(img * 0, text, px, (at, y), fill, edge, align=align, fit=w - 3, **kw)
    return f


def title(text, left=26, right=None, y=10):
    """Screen title between two wings."""
    def f(img):
        r = right or img.shape[1] - 28
        new = img.copy()
        new[:, left:r] = 0
        return letters(new, text, 13, ((left + r) / 2, y), edge=(0, 62, 80), width=1.4, halo=(0, 112, 146),
                       fit=r - left - 6)
    return f


def bar(text, row, x, align="c", px=14, clear=None, y=10):
    """Text on a bar whose colour only changes from left to right."""
    def f(img):
        new, h = img.copy(), img.shape[0]
        a, b = clear or (0, img.shape[1])
        # The old letters' soft edge can touch this row; a wide median removes it.
        near = np.pad(img[row, a:b], ((20, 20), (0, 0)), "reflect", reflect_type="odd")
        new[3:h - 3, a:b] = np.median(np.lib.stride_tricks.sliding_window_view(near, 41, 0), 2)
        return letters(new, text, px, (x, y), edge=INK, align=align, fit=b - a - 4)
    return f


def answer(text):
    def f(img):
        new = img.copy()
        new[9:27, 19:89] = img[17, 17]
        return letters(new, text, 15, (55, 17.5), INK)
    return f


def confirm(img):
    for text, x, a, b in (("OK", 113, 107, 150), ("Cancel", 252, 247, 335)):
        img = bar(text, 17, x, "l", 13, (a, b))(img)
    return img


def ok(img):
    mask = np.zeros(img.shape[:2], np.uint8)
    u = img.astype(np.uint8)
    mask[2:16, 4:57] = ((img[..., 2] > 100) | (img[..., 0] - img[..., 1] > 58) & (img[..., 1] < 150))[2:16, 4:57]
    mask = cv2.dilate(mask, np.ones((3, 3), np.uint8))
    rgb = cv2.inpaint(u[..., :3].copy(), mask, 3, cv2.INPAINT_TELEA)
    a = cv2.inpaint(u[..., 3].copy(), mask, 3, cv2.INPAINT_TELEA)
    return letters(np.dstack([rgb, a]).astype(np.float32), "OK!", 14, (30, 9), edge=(255, 85, 0), width=1.2)


DAY, LEFT = 104, 225                        # where the two numbers of the day counter go


def counter(img):
    new = img.copy()
    new[:, 60:262] = (0, 0, 0, 136)
    kw = dict(fill=(255, 238, 153), edge=(60, 50, 20), width=.7)
    new = letters(new, "Day", 13, (DAY - 12, 13), align="r", **kw)
    return letters(new, "Actions left:", 13, (LEFT - 13, 13), align="r", **kw)


def menu(text, color):
    return lambda img: letters(img * 0, text, 11, (12, 7.5), edge=color, width=2.1, align="l", fit=106)


def upright(text, center, edge, halo):
    """Name that runs from top to bottom: drawn lying down, then turned."""
    def f(img):
        h, w = img.shape[:2]
        flat = letters(np.zeros((w, h, 4), np.float32), text, 19, (center, w - 25), edge=edge, width=1.4,
                       halo=halo, soft=5, weight="Black", fit=h - 24)
        return np.rot90(flat, -1).copy()
    return f


def portrait(text, px=24):
    """Name on a see-through band over the picture: fill in the old letters, then write the new ones."""
    def f(img, bright):
        old = np.zeros(img.shape[:2], np.uint8)
        old[197:225, 1:79] = bright[197:225, 1:79, :3].min(2) > 200
        ring = cv2.dilate(old, np.ones((3, 3), np.uint8)) - old
        fill, edge = (np.median(img[m > 0], 0)[:3] for m in (old, ring))
        mask = cv2.dilate(old, np.ones((7, 7), np.uint8))
        new, band = img.copy(), slice(197, 225)         # only use colours from inside the band
        inside = np.where(img[band, :, 3] > 0)[1]
        cols = slice(inside.min(), inside.max() + 1)
        new[band, cols, :3] = cv2.inpaint(img[band, cols, :3].astype(np.uint8), mask[band, cols], 4, cv2.INPAINT_TELEA)
        return letters(new, text, px, (39.5, 210), fill, edge, 2, weight="Black", fit=68)
    f.pair = True
    return f


def star(size, cx, cy, r):
    a = np.arange(10) * np.pi / 5 - np.pi / 2 + .1
    d = np.where(np.arange(10) % 2, r * .52, r)
    m = np.zeros((size[1] * S, size[0] * S), np.uint8)
    cv2.fillPoly(m, [np.stack([(cx + d * np.cos(a)) * S, (cy + d * np.sin(a)) * S], 1).round().astype(int)], 255)
    return grow(m, 1.2)


def logo(img):
    cut, size = 92, (img.shape[1], img.shape[0])
    first = shape(size, "Prisma", 48, (103, 35), "Black", "l", 154)
    last = shape(size, "Illya", 48, (384, 35), "Black", "r", 101)
    text, st = np.maximum(first, last), star(size, 271, 38, 12.5)
    both = np.maximum(text, st)
    left = np.zeros(size[::-1], np.uint8)       # "Fate/kaleid liner" stays; its glow must run on behind the title
    left[:, :cut] = ((img[:, :cut, :3].min(2) < 190) & (img[:, :cut, 3] > 200)) * 255
    halo = np.maximum(grow(both, 6), grow(cv2.resize(left, None, fx=S, fy=S, interpolation=0), 5))
    new = np.zeros_like(img)
    new = over(new, np.clip(1.5 * small(cv2.GaussianBlur(halo, (0, 0), 2.2 * S)), 0, 1), WHITE)
    new = over(new, small(grow(both, 3.6)), (85, 51, 34))
    new = over(new, small(grow(text, 1)), (255, 214, 226))
    t = np.clip((np.arange(size[1]) - 16) / 40, 0, 1)[:, None, None]
    pink = np.array((255, 104, 164)) * (1 - t) + np.array((255, 176, 186)) * t
    new = over(new, small(text), np.broadcast_to(pink, new[..., :3].shape))
    new = over(new, small(st), (255, 221, 144))
    keep = img.copy()
    keep[:, cut:] = 0
    return over(new, keep[..., 3] / 255, keep[..., :3])


NOTICE = """Uploading or distributing game
software over the internet without
the rights holder's permission is
strictly prohibited by law, and so is
downloading it while knowing it was
distributed illegally. Thank you for
your understanding and cooperation.""".split("\n")


def notice(img):
    new = np.full_like(img, 255)
    new = letters(new, "< Notice >", 15, (160, 47), (0, 0, 0), weight="Medium")
    for i, line in enumerate(NOTICE):
        new = letters(new, line, 14, (26, 75 + 21 * i), (0, 0, 0), weight="Medium", align="l", fit=270)
    return new


BROWN, PINK = (170, 136, 102), (238, 85, 119)
M, B, R, C = "layout_story/map/map_menu_window.arc:", "layout_battle_set/", "layout_battle_set/room_final/", "layout_common/"
IMAGES = {
    "layout_battle/battle_difficulty_select.arc:difficulty_title": title("Difficulty"),
    "layout_battle/battle_end.arc:battle_end": bar("START: End Battle", 3, 75),
    B + "charatter_choice.arc:characterselect_title": title("Select Character"),
    B + "charatter_choice_com.arc:com": title("Select COM Character", 29, 198, 13),
    B + "ok.arc:ok": ok,
    R + "final_easy.arc:easy": label("Weak", 13, y=9, edge=(85, 85, 85), width=1.4),
    R + "final_normal.arc:normal": label("Normal", 13, y=9, edge=(85, 85, 85), width=1.4),
    R + "final_hard.arc:hard": label("Max", 13, y=9, edge=(85, 85, 85), width=1.4),
    R + "single.arc:single_title": title("Solo"),
    R + "team_ruby.arc:team_ruby": title("Team Ruby", 0, 108, 12),
    R + "team_sapphire.arc:team_sapphire": title("Team Sapphire", 0, 108, 12),
    "z_dwe_test/layout_battle_set/team_ruby.arc:team_ruby": title("Team Ruby", 0, 108, 12),
    "z_dwe_test/layout_battle_set/team_ruby.arc:team_sapphire": title("Team Sapphire", 0, 108, 12),
    B + "wait.arc:wait_tex": label("Waiting for other players...", 14, y=10, edge=None),
    C + "button_click_b_close.arc:button_txt_close": label("Close"),
    C + "button_click_b_close.arc:button_txt_out": label("Remove", y=8),
    C + "button_click_b_menu.arc:button_txt_menu": label("Menu", 12),
    C + "button_click_up.arc:button_txt_deck": label("Deck"),
    C + "button_click_up.arc:hyoujikirikae": label("Switch View"),
    C + "oncemore.arc:oncemore": bar("START: Hear It Again", 3, 90),
    C + "save_no.arc:no_off": answer("B: No"),
    C + "save_no.arc:no_on": answer("B: No"),
    C + "save_yes.arc:yes_off": answer("A: OK"),
    C + "save_yes.arc:yes_on": answer("A: OK"),
    "layout_custom/button_deck_change.arc:button_txt_change": label("Edit", x=14, y=8),
    "layout_custom/button_deck_in.arc:button_txt_add": label("Add", y=8),
    "layout_custom/button_deck_in.arc:button_txt_back": label("Back", y=8),
    "layout_custom/button_use.arc:button_txt_use": label("In Use"),
    "layout_custom/custom_bg_down01.arc:deck_title": title("Select Deck"),
    "layout_custom/custom_deck_down.arc:deck_font_eins": label("Ein", 13, 25, 8, WHITE, INK),
    "layout_custom/custom_deck_down.arc:deck_font_zwei": label("Zwei", 13, 25, 8, WHITE, INK),
    "layout_custom/custom_deck_down.arc:deck_font_drei": label("Drei", 13, 24, 8, WHITE, INK),
    # A counter word after "12/109"; English needs none.
    "layout_custom/custom_list_rate_up.arc:list_type": lambda img: img * 0,
    "layout_logo/caution.arc:caution": notice,
    "layout_option/reset.arc:reset": bar("START: Reset Settings", 3, 293, "r"),
    "layout_story/chara_select_AB.arc:character_A_B": confirm,
    "layout_story/chara_select_bg.arc:characterselect_title": title("Select Character"),
    "layout_story/map/map_bg.arc:bar_up": counter,
    "layout_story/select_illya.arc:name_illya_new": upright("Illyasviel von Einzbern", 160, (255, 102, 153), (255, 17, 102)),
    "layout_story/select_luvia.arc:name_luvia": upright("Luviagelita Edelfelt", 160, (102, 136, 255), (17, 68, 255)),
    "layout_story/select_miyu.arc:name_miu": upright("Miyu", 160, (187, 102, 255), (136, 51, 255)),
    "layout_story/select_rin.arc:name_rin_new": upright("Tohsaka Rin", 160, (255, 34, 34), (255, 34, 34)),
    "layout_title/title_up.arc:titlerogo": logo,
}
for i, t in enumerate(("Deck Editor", "Gallery", "Save", "Quit to Title", "Options", "Back"), 2):
    IMAGES[M + "txt_%02d" % i], IMAGES[M + "txt_select_%02d" % i] = menu(t, BROWN), menu(t, PINK)
for who, t, off in (("illya", "Illya", "noserect"), ("luvia", "Luvia", "noselect"), ("miyu", "Miyu", "noselect"),
                    ("rin", "Rin", "noselect")):
    for state in ("select", off):
        IMAGES["layout_story/select_%s.arc:story_%s_%s" % (who, who, state)] = portrait(t)
# The two numbers of the day counter move to their place in the English text.
MOVE = {"layout_story/map/map_bg.arc": {"Null_count_1": DAY - 160, "Null_count_2": LEFT - 160}}


def find(root, name):
    arc, image = name.split(":")
    b = open(os.path.join(root, "layout", arc), "rb").read()
    o, n = next(v for k, v in bclim.arc_files(b).items() if k.endswith("/" + image + ".bclim"))
    return b[o:o + n]


def move_panes(b, moves):
    for path, (o, n) in bclim.arc_files(b).items():
        p = o + struct.unpack_from("<H", b, o + 6)[0] if path.endswith(".bclyt") else o + n
        while p < o + n:
            name = bytes(b[p + 12:p + 36]).split(b"\0")[0].decode("ascii", "replace")
            if b[p:p + 4] == b"pan1" and name in moves:
                struct.pack_into("<f", b, p + 36, moves.pop(name))
            p += struct.unpack_from("<I", b, p + 4)[0]
    if moves:
        raise ValueError("not found: %s" % moves)


def main():
    root, out = sys.argv[1:3]
    new, shots = {}, []
    for name, draw in IMAGES.items():
        old = find(root, name)
        px = bclim.decode(old).astype(np.float32)
        if hasattr(draw, "pair"):
            bright = bclim.decode(find(root, name.rsplit("_", 1)[0] + "_select"))
            res = draw(px, bright)
        else:
            res = draw(px)
        new[old] = bclim.encode(old, np.clip(res.round(), 0, 255).astype(np.uint8))
        shots.append((px.astype(np.uint8), bclim.decode(new[old])))
    arcs = places = 0
    for d, _, names in os.walk(os.path.join(root, "layout")):
        for n in sorted(names):
            path = os.path.join(d, n)
            rel = os.path.relpath(path, root).replace("\\", "/")
            if not n.endswith(".arc"):
                continue
            b, count = bytearray(open(path, "rb").read()), 0
            for k, (o, size) in bclim.arc_files(b).items():
                data = new.get(bytes(b[o:o + size]))
                if data:
                    b[o:o + size] = data
                    count += 1
            if not count:
                continue
            if rel[7:] in MOVE:
                move_panes(b, dict(MOVE[rel[7:]]))
            dest = os.path.join(out, "romfs", rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            open(dest, "wb").write(b)
            arcs, places = arcs + 1, places + count
    print("%d images in English, %d places in %d archives" % (len(new), places, arcs))
    if len(sys.argv) > 3:
        preview(shots, sys.argv[3])


def preview(shots, path, z=3):
    page = Image.new("RGB", (1900, 6000), (90, 110, 140))
    x = y = tall = 0
    for pair in shots:
        side = pair[0].shape[0] > 100 or pair[0].shape[1] < 200
        ims = [Image.fromarray(p) for p in pair]
        k = 2 if ims[0].height > 100 else z
        ims = [i.resize((i.width * k, i.height * k), 0) for i in ims]
        w, h = (sum(i.width for i in ims) + 14, ims[0].height + 8) if side else (ims[0].width + 10, 2 * ims[0].height + 12)
        if x + w > page.width:
            x, y, tall = 0, y + tall, 0
        page.paste(ims[0], (x, y), ims[0])
        page.paste(ims[1], (x + ims[0].width + 4, y) if side else (x, y + ims[0].height + 4), ims[1])
        x, tall = x + w, max(tall, h)
    page.crop((0, 0, 1900, y + tall)).save(path)


if __name__ == "__main__":
    main()
