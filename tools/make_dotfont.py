#!/usr/bin/env python3
"""Generate dot-matrix TTF fonts (round dots) from the X11 5x7 bitmap font (public domain).
Usage: make_dotfont.py 5x7.bdf OUT_DIR
Produces: dot_regular/medium/bold (+ _italic variants) as .ttf  (Latin, Cyrillic, digits, punctuation).
"""
import math, re, sys, os
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

C = 112            # one dot-grid cell in font units (UPM 1000)
ADV = 6 * C        # advance = 5 columns + 1 empty column
UPM = 1000

# U+20BD (ruble) is absent in 5x7, draw it by hand: (rows top->bottom, 5 cols wide)
EXTRA = {0x20BD: (5, 7, 0, -1, ["E0", "90", "90", "E0", "E0", "80", "80"])}

def parse_bdf(path):
    glyphs, cur = {}, None
    for line in open(path, encoding="latin-1"):
        p = line.split()
        if not p:
            continue
        k = p[0]
        if k == "STARTCHAR":
            cur = {"rows": []}
        elif k == "ENCODING":
            cur["enc"] = int(p[1])
        elif k == "BBX":
            cur["bbx"] = tuple(int(x) for x in p[1:5])
        elif k == "BITMAP":
            cur["inbmp"] = True
        elif k == "ENDCHAR":
            if cur.get("enc", -1) >= 0:
                glyphs[cur["enc"]] = cur
            cur = None
        elif cur is not None and cur.get("inbmp"):
            cur["rows"].append(p[0])
    out = {}
    for enc, g in glyphs.items():
        w, h, xo, yo = g["bbx"]
        out[enc] = (w, h, xo, yo, g["rows"])
    out.update(EXTRA)
    return out

def circle(pen, cx, cy, r):
    # closed quadratic contour: 8 off-curve points on a circle (clockwise = TrueType outer)
    k = r / math.cos(math.pi / 8)
    pts = []
    for i in range(8):
        a = -(math.pi / 8 + i * math.pi / 4)
        pts.append((round(cx + k * math.cos(a)), round(cy + k * math.sin(a))))
    pen.qCurveTo(*pts, None)
    pen.closePath()

def make_glyph(bm, radius, shear):
    pen = TTGlyphPen(None)
    if bm:
        w, h, xo, yo, rows = bm
        for ri, row in enumerate(rows):
            bits = int(row, 16) << (4 * (2 - len(row))) if len(row) < 2 else int(row, 16)
            nbits = 8 * ((len(row) + 1) // 2)
            for ci in range(w):
                if (bits >> (nbits - 1 - ci)) & 1:
                    cx = (xo + ci + 1.0) * C
                    cy = (yo + (h - 1 - ri) + 0.5) * C
                    circle(pen, cx + shear * cy, cy, radius)
    return pen.glyph()

def build(bdf, path, name, radius, shear, bold, italic):
    order = [".notdef"]
    cmap, glyphs, metrics = {}, {}, {}
    glyphs[".notdef"] = make_glyph(None, 0, 0)
    metrics[".notdef"] = (ADV, 0)
    for enc in sorted(bdf):
        if enc < 0x20 or enc > 0x2FFF and enc not in (0x20BD,):
            if not (0x20 <= enc <= 0x2FFF or enc == 0x20BD):
                continue
        if 0x7F <= enc <= 0x9F:
            continue
        gn = "space" if enc == 0x20 else f"uni{enc:04X}"
        order.append(gn)
        cmap[enc] = gn
        glyphs[gn] = make_glyph(bdf[enc] if enc != 0x20 else None, radius, shear)
        metrics[gn] = (ADV, 0)
    for extra in (0xA0,):   # nbsp -> space glyph
        cmap[extra] = "space"
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphs)
    gl = fb.font["glyf"]
    fb.setupHorizontalMetrics({g: (ADV, getattr(gl[g], "xMin", 0) or 0) for g in order})
    fb.setupHorizontalHeader(ascent=800, descent=-220, lineGap=0)
    style = ("Bold " if bold else "") + ("Italic" if italic else "")
    fb.setupNameTable({"familyName": name, "styleName": style.strip() or "Regular"})
    fsel = (0x20 if bold else 0) | (0x01 if italic else 0) or 0x40
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-220, sTypoLineGap=0,
                usWinAscent=900, usWinDescent=300, sxHeight=560, sCapHeight=672,
                fsSelection=fsel, usWeightClass=700 if bold else 400)
    fb.font["head"].macStyle = (1 if bold else 0) | (2 if italic else 0)
    fb.setupPost(isFixedPitch=1)
    fb.save(path)

def main():
    bdf = parse_bdf(sys.argv[1])
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    weights = {"regular": (0.40 * C, False), "medium": (0.45 * C, False), "bold": (0.50 * C, True)}
    for wn, (r, b) in weights.items():
        for it in (False, True):
            fn = f"dot_{wn}{'_italic' if it else ''}.ttf"
            build(bdf, os.path.join(out, fn), "Dot Matrix", r, 0.20 if it else 0.0, b, it)
            print("wrote", fn)

if __name__ == "__main__":
    main()
