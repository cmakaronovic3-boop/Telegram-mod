#!/usr/bin/env python3
"""Diagnostics: compare original and rebuilt APK (entries, compression, native libs, signatures)."""
import sys, zipfile

a, b = zipfile.ZipFile(sys.argv[1]), zipfile.ZipFile(sys.argv[2])
ia = {i.filename: i for i in a.infolist()}
ib = {i.filename: i for i in b.infolist()}
print(f"entries: original={len(ia)} rebuilt={len(ib)}")
miss = sorted(set(ia) - set(ib))
extra = sorted(set(ib) - set(ia))
print("missing in rebuilt:", len(miss)); [print("  -", n) for n in miss[:40]]
print("extra in rebuilt:", len(extra)); [print("  +", n) for n in extra[:40]]
chg = []
for n in sorted(set(ia) & set(ib)):
    x, y = ia[n], ib[n]
    if x.compress_type != y.compress_type or x.file_size != y.file_size:
        chg.append((n, x.compress_type, y.compress_type, x.file_size, y.file_size))
print("entries changed (compression/size):", len(chg))
for n, c1, c2, s1, s2 in chg:
    if n.startswith(("lib/", "resources.arsc", "AndroidManifest")) or n.endswith(".dex"):
        print(f"  {n}: method {c1}->{c2}, size {s1}->{s2}")
print("native libs (stored=0, deflated=8):")
for n in sorted(ib):
    if n.startswith("lib/"):
        print(f"  {n}: orig={ia[n].compress_type if n in ia else '-'} new={ib[n].compress_type}")
print("META-INF orig:", [n for n in ia if n.startswith("META-INF/") and n.count("/") == 1][:10])
print("META-INF new :", [n for n in ib if n.startswith("META-INF/") and n.count("/") == 1][:10])
