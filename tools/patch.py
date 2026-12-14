#!/usr/bin/env python3
"""Visual-only patch of an apktool-decoded Telegram: dot-matrix fonts + black theme.
Usage: patch.py DECODED_DIR FONTS_DIR [ACCENT_HEX]
"""
import colorsys, glob, os, re, shutil, sys

root, fonts, accent_hex = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "FF3B30")
MODE = sys.argv[4] if len(sys.argv) > 4 else "full"   # full | assets (no smali changes)
ACCENT = tuple(int(accent_hex[i:i + 2], 16) for i in (0, 2, 4))

# ---------------------------------------------------------------- 1. fonts
FONT_MAP = {  # asset name in Telegram -> generated dot font
    "rmedium.ttf": "dot_medium.ttf", "rmediumitalic.ttf": "dot_medium_italic.ttf",
    "ritalic.ttf": "dot_regular_italic.ttf", "rmono.ttf": "dot_regular.ttf",
    "rmono_var.ttf": "dot_regular.ttf", "rextrabold.ttf": "dot_bold.ttf",
    "rcondensedbold.ttf": "dot_bold.ttf", "mw_bold.ttf": "dot_bold.ttf",
    "mw_bolditalic.ttf": "dot_bold_italic.ttf",
}
fdir = os.path.join(root, "assets", "fonts")
for dst, src in FONT_MAP.items():
    if os.path.exists(os.path.join(fdir, dst)):
        shutil.copy(os.path.join(fonts, src), os.path.join(fdir, dst))
shutil.copy(os.path.join(fonts, "dot_regular.ttf"), os.path.join(fdir, "dot_regular.ttf"))
shutil.copy(os.path.join(fonts, "dot_bold.ttf"), os.path.join(fdir, "dot_bold.ttf"))
print("fonts replaced")

# ---------------------------------------------------------------- 2. black theme
FORCE_BLACK = re.compile(r"^(windowBackgroundWhite|windowBackgroundGray|actionBarDefault|actionBarDefaultArchived|"
                         r"chat_wallpaper.*|chats_menuBackground|dialogBackground|dialogBackgroundGray|"
                         r"avatar_backgroundActionBarBlue|chat_messagePanelBackground|chat_emojiPanelBackground)$")

GRAYS = [(re.compile(r"^chat_outBubble(Gradient\d*|Selected|Shadow)?$"), 0x2B2B2B),
         (re.compile(r"^chat_inBubble(Selected|Shadow)?$"), 0x1A1A1A)]

def to_signed(v):
    return v - (1 << 32) if v >= (1 << 31) else v

def transform(argb):
    u = argb & 0xFFFFFFFF
    a, r, g, b = (u >> 24) & 255, (u >> 16) & 255, (u >> 8) & 255, u & 255
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if s < 0.14:                         # neutral
        if l < 0.40:
            l = 0.03 + l * 0.45
        rr, gg, bb = colorsys.hls_to_rgb(h, l, 0)
    elif 0.50 <= h <= 0.72:              # blue family -> accent
        if l >= 0.35:
            rr, gg, bb = (c / 255 for c in ACCENT)
        else:
            rr, gg, bb = colorsys.hls_to_rgb(h, 0.03 + l * 0.45, 0.0)
    elif l < 0.32:                       # other dark colours -> dark neutral
        rr, gg, bb = colorsys.hls_to_rgb(h, 0.03 + l * 0.45, 0.0)
    else:
        return argb
    out = (a << 24) | (round(rr * 255) << 16) | (round(gg * 255) << 8) | round(bb * 255)
    return to_signed(out)

adir = os.path.join(root, "assets")
night = os.path.join(adir, "night.attheme")
lines_out = []
for line in open(night, encoding="utf-8").read().splitlines():
    if "=" not in line:
        lines_out.append(line); continue
    k, v = line.split("=", 1)
    try:
        val = int(v)
    except ValueError:
        lines_out.append(line); continue   # e.g. WPS / wallpaper payload
    if FORCE_BLACK.match(k.strip()):
        val = to_signed(((val & 0xFFFFFFFF) >> 24) << 24)   # keep alpha, colour -> pure black
    elif any(p.match(k.strip()) for p, _ in GRAYS):
        gray = next(c for p, c in GRAYS if p.match(k.strip()))
        val = to_signed((((val & 0xFFFFFFFF) >> 24) << 24) | gray)
    else:
        val = transform(val)
    lines_out.append(f"{k}={val}")
black = "\n".join(lines_out) + "\n"
for name in ("night", "darkblue", "day", "arctic", "bluebubbles"):
    open(os.path.join(adir, name + ".attheme"), "w", encoding="utf-8").write(black)
print("themes rewritten:", len(lines_out), "keys")

# ---------------------------------------------------------------- 3. Typeface.DEFAULT -> dot font
if MODE == "assets":
    print("mode=assets: smali not touched")
    sys.exit(0)
loader_cls = loader_m = None
for f in glob.glob(os.path.join(root, "smali*", "**", "*.smali"), recursive=True):
    t = open(f, encoding="utf-8").read()
    if "Could not get typeface" in t and '"fonts/rmedium.ttf"' in t:
        m = re.search(r"\.method public static (\w+)\(Ljava/lang/String;\)Landroid/graphics/Typeface;", t)
        if m:
            loader_cls = re.search(r"\.class .*?(L[^;]+;)", t).group(1)
            loader_m, loader_file = m.group(1), f
            break
assert loader_cls, "font loader not found"
print("font loader:", loader_cls, loader_m)

pat = re.compile(r"^(\s*)sget-object (v\d+), Landroid/graphics/Typeface;->(DEFAULT|DEFAULT_BOLD):Landroid/graphics/Typeface;$", re.M)
cnt = 0
for f in glob.glob(os.path.join(root, "smali*", "**", "*.smali"), recursive=True):
    if f == loader_file:
        continue
    t = open(f, encoding="utf-8").read()
    if "Landroid/graphics/Typeface;->DEFAULT" not in t:
        continue
    def rep(m):
        global cnt; cnt += 1
        asset = "dot_bold" if m.group(3) == "DEFAULT_BOLD" else "dot_regular"
        ind, reg = m.group(1), m.group(2)
        return (f'{ind}const-string {reg}, "fonts/{asset}.ttf"\n'
                f'{ind}invoke-static/range {{{reg} .. {reg}}}, {loader_cls}->{loader_m}(Ljava/lang/String;)Landroid/graphics/Typeface;\n'
                f'{ind}move-result-object {reg}')
    open(f, "w", encoding="utf-8").write(pat.sub(rep, t))
print("Typeface.DEFAULT usages patched:", cnt)
