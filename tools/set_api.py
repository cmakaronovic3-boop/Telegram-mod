#!/usr/bin/env python3
"""Replace Telegram's official api_id/api_hash with your own (from my.telegram.org).
Usage: set_api.py DECODED_DIR API_ID API_HASH
"""
import glob, os, re, sys

root, api_id, api_hash = sys.argv[1], sys.argv[2], sys.argv[3]
assert api_id.isdigit(), "api_id must be a number"
assert re.fullmatch(r"[0-9a-f]{32}", api_hash), "api_hash must be 32 hex chars"
OLD_HASH = "014b35b6184100b085b0d0572f9b5103"

done = 0
for f in glob.glob(os.path.join(root, "smali*", "**", "*.smali"), recursive=True):
    t = open(f, encoding="utf-8").read()
    if OLD_HASH not in t:
        continue
    t = t.replace(OLD_HASH, api_hash)
    # official id is 4 (Android): const/4 vN, 0x4 followed by sput vN, ...:I
    pat = re.compile(r"const/4 (v\d+), 0x4\n(\s*sput \1, [^\n]+:I)")
    t, n = pat.subn(lambda m: f"const {m.group(1)}, {int(api_id)}\n{m.group(2)}", t, count=1)
    assert n == 1, f"api_id constant not found in {f}"
    open(f, "w", encoding="utf-8").write(t)
    print("patched", f)
    done += 1
assert done == 1, f"expected 1 file with the official hash, found {done}"
print(f"api_id={api_id} api_hash={api_hash[:4]}... set")
