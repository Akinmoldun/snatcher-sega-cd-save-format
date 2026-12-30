#!/usr/bin/env python3
"""Round-trip check: parse -> pack -> compare bytes for all four samples."""
import hashlib, os, subprocess, sys

BASE = "samples/snatcher"
NAMES = ["act1", "act2", "act3", "best"]

def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

ok = True
for n in NAMES:
    src = f"{BASE}/SNATCHER.brm.{n}"
    js = f"/tmp/scratchpad/{n}.json"
    out = f"/tmp/scratchpad/{n}.roundtrip.brm"
    subprocess.run([sys.executable, "snatcher.py", "parse", src, js], check=True)
    subprocess.run([sys.executable, "snatcher.py", "pack", js, out], check=True)
    if open(src, "rb").read() == open(out, "rb").read():
        print(f"{n}: ROUND-TRIP OK  ({sha(src)[:12]})")
    else:
        ok = False
        print(f"{n}: MISMATCH")
        # show first differing byte
        a = open(src, "rb").read(); b = open(out, "rb").read()
        for i in range(min(len(a), len(b))):
            if a[i] != b[i]:
                print(f"  first diff at 0x{i:04x}: {a[i]:02x} vs {b[i]:02x}")
                break

sys.exit(0 if ok else 1)
