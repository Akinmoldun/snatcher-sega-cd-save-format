#!/usr/bin/env python3
"""Round-trip check: parse -> pack -> compare bytes for all four samples."""
import hashlib, os, subprocess, sys

BASE = "samples/snatcher"
NAMES = ["act1", "act2", "act3", "best"]

OUT_DIR = "/tmp/scratchpad"


def sha(data):
    return hashlib.sha256(data).hexdigest()


os.makedirs(OUT_DIR, exist_ok=True)
ok = True
for n in NAMES:
    src = f"{BASE}/SNATCHER.brm.{n}"
    js = f"{OUT_DIR}/{n}.json"
    out = f"{OUT_DIR}/{n}.roundtrip.brm"
    subprocess.run([sys.executable, "snatcher.py", "parse", src, js], check=True)
    subprocess.run([sys.executable, "snatcher.py", "pack", js, out], check=True)
    with open(src, "rb") as f:
        a = f.read()
    with open(out, "rb") as f:
        b = f.read()
    if a == b:
        print(f"{n}: ROUND-TRIP OK  ({sha(a)[:12]})")
    else:
        ok = False
        print(f"{n}: MISMATCH")
        for i in range(min(len(a), len(b))):
            if a[i] != b[i]:
                print(f"  first diff at 0x{i:04x}: {a[i]:02x} vs {b[i]:02x}")
                break
        else:
            print(f"  length mismatch: {len(a)} vs {len(b)}")

sys.exit(0 if ok else 1)
