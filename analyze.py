#!/usr/bin/env python3
"""Analyze the four Snatcher samples: which 64-byte sectors vary, and the
byte-level changed regions between pairs. Writes a report to stdout.
"""
import collections
import math

BASE = "samples/snatcher"
NAMES = ["act1", "act2", "act3", "best"]
FILES = {n: f"{BASE}/SNATCHER.brm.{n}" for n in NAMES}
SECTOR = 64
INTERNAL = 8192
NSEC = INTERNAL // SECTOR  # 128


def load(n):
    with open(FILES[n], "rb") as f:
        data = f.read(INTERNAL)
    assert len(data) == INTERNAL
    return data


def main():
    D = {n: load(n) for n in NAMES}

    # --- sector variability: a sector is "variable" if not all samples agree
    print("=== SECTOR VARIABILITY (64-byte sectors) ===")
    var_sectors = []
    for i in range(NSEC):
        off = i * SECTOR
        chunk = D[NAMES[0]][off:off + SECTOR]
        if any(D[n][off:off + SECTOR] != chunk for n in NAMES[1:]):
            var_sectors.append(i)
    print(f"variable sectors: {len(var_sectors)} of {NSEC}")
    print("indices:", var_sectors)
    print()

    # --- per-sector, which samples differ from act1
    print("=== SECTORS WHERE act1 DIFFERS FROM others ===")
    for i in var_sectors:
        off = i * SECTOR
        diff_with = [n for n in NAMES[1:] if D[n][off:off + SECTOR] != D["act1"][off:off + SECTOR]]
        print(f"  sector {i:3d} (0x{off:04x}): differs in {diff_with}")
    print()

    # --- byte-level changed regions for each pair vs act1
    for other in ["act2", "act3", "best"]:
        a, b = D["act1"], D[other]
        diffs = []
        i = 0
        while i < INTERNAL:
            if a[i] != b[i]:
                j = i
                while j < INTERNAL and a[j] != b[j]:
                    j += 1
                diffs.append((i, j, j - i))
                i = j
            else:
                i += 1
        total = sum(d[2] for d in diffs)
        print(f"=== act1 vs {other}: {len(diffs)} changed regions, {total} bytes ===")
        # histogram of region sizes
        sizes = collections.Counter()
        for s, e, l in diffs:
            if l == 1:
                bucket = "1"
            elif l == 2:
                bucket = "2"
            elif l <= 4:
                bucket = "<=4"
            elif l <= 8:
                bucket = "<=8"
            elif l <= 16:
                bucket = "<=16"
            else:
                bucket = ">16"
            sizes[bucket] += 1
        print("  region size buckets:", dict(sizes))
    print()

    # --- 'best' reuse: sectors where best matches exactly one of act1/2/3
    print("=== 'best' composition (sectors matching exactly one source) ===")
    for src in NAMES[:3]:
        owned = []
        for i in range(NSEC):
            off = i * SECTOR
            sec = D["best"][off:off + SECTOR]
            if sec == D[src][off:off + SECTOR]:
                # check it does NOT match the other two
                others = [o for o in NAMES[:3] if o != src and D[o][off:off + SECTOR] == sec]
                if not others:
                    owned.append(i)
        print(f"  sectors unique to {src}: {owned}")
    print()

    # --- volume label sector
    print("=== VOLUME LABEL SECTOR (127) ===")
    vol = D["act1"][127 * SECTOR:128 * SECTOR]
    print(repr(vol))
    print()

    # --- compression / encoding analysis
    print("=== ENCODING ANALYSIS ===")
    region = D["act1"][0x0080:0x0dc0]
    c = collections.Counter(region)
    ent = -sum((v / len(region)) * math.log2(v / len(region)) for v in c.values() if v > 0)
    print(f"save-data region 0x0080..0x0dc0: {len(region)} bytes, entropy {ent:.3f} bits/byte")
    print(f"distinct byte values: {len(c)}, top: {c.most_common(5)}")
    print(f"0x03 share: {c.get(3,0)/len(region):.1%}")
    print("conclusion: tested compression probes failed (see compression_test.py);")
    print("treated as raw game-state bytes.")
    print()

    # --- sector classification
    print("=== SECTOR CLASSIFICATION ===")
    for i in range(INTERNAL // SECTOR):
        off = i * SECTOR
        chunk = D["act1"][off:off + SECTOR]
        if chunk == b"\x00" * SECTOR:
            kind = "empty"
        elif i == 127:
            kind = "volume_label"
        elif i == 1:
            kind = "header (4-byte seed + 60 bytes)"
        elif 2 <= i <= 54:
            kind = "raw_game_state"
        else:
            kind = "other_nonzero"
        if kind != "empty":
            print(f"  sector {i:3d} (0x{off:04x}): {kind}")


if __name__ == "__main__":
    main()
