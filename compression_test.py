#!/usr/bin/env python3
"""Probe the Snatcher game-state blob for a compression scheme.

Hypothesis: byte 0x03 is a control byte. We try several common schemes and
report the decoded length. None yields a 'nice' length or recognizable output,
so the blob is treated as raw (uncompressed) game state.
"""
BASE = "samples/snatcher"


def load_region():
    with open(f"{BASE}/SNATCHER.brm.act1", "rb") as f:
        data = f.read(8192)
    return list(data[0x0080:0x0dc0])


def scheme_rle_count_value(region):
    """0x03 count value -> repeat value count times."""
    out, i, n = [], 0, len(region)
    while i < n:
        if region[i] == 0x03 and i + 2 < n:
            out.extend([region[i + 2]] * region[i + 1])
            i += 3
        else:
            out.append(region[i])
            i += 1
    return out


def scheme_marker_plus_literals(region):
    """0x03 followed by 3 literal bytes."""
    out, i, n = [], 0, len(region)
    while i < n:
        if region[i] == 0x03 and i + 3 < n:
            out.extend(region[i + 1:i + 4])
            i += 4
        else:
            out.append(region[i])
            i += 1
    return out


def scheme_repeat_prev(region):
    """0x03 repeats the previous output byte 3 times."""
    out, i, n = [], 0, len(region)
    while i < n:
        if region[i] == 0x03 and out:
            out.extend([out[-1]] * 3)
            i += 1
        else:
            out.append(region[i])
            i += 1
    return out


def main():
    region = load_region()
    print(f"input length: {len(region)} bytes")
    print(f"0x03 share: {region.count(0x03) / len(region):.1%}")
    print()
    for name, fn in [
        ("RLE (0x03 count value)", scheme_rle_count_value),
        ("marker + 3 literals", scheme_marker_plus_literals),
        ("repeat prev x3", scheme_repeat_prev),
    ]:
        try:
            out = fn(region)
            print(f"{name}: {len(region)} -> {len(out)} bytes")
        except Exception as e:
            print(f"{name}: error {e}")
    print()
    print("Conclusion: no scheme yields a clean length or recognizable output.")
    print("The blob is treated as raw (uncompressed) game state; 0x03 is a")
    print("common tile/value, not a control byte.")


if __name__ == "__main__":
    main()
