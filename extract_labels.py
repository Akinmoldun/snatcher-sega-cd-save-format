#!/usr/bin/env python3
"""Extract Sega CD backup-RAM volume label fields into a readable text file."""
import sys

from snatcher import VOLUME_OFFSET, VOLUME_SECTOR, _ascii, parse


def format_labels(path):
    obj = parse(path)
    vol_region = next(r for r in obj["regions"] if r["name"] == "volume_label")
    raw_vol = bytes.fromhex(vol_region["hex"])

    lines = [
        f"File: {path}",
        f"Volume sector: {VOLUME_SECTOR} (offset 0x{VOLUME_OFFSET:04x}, {len(raw_vol)} bytes)",
        "",
        "Fields:",
    ]
    for field in vol_region["fields"]:
        if field["offset"] >= 0:
            abs_off = VOLUME_OFFSET + field["offset"]
            lines.append(
                f"  {field['name']}: {field['value']!r} "
                f"(sector offset {field['offset']}, file offset 0x{abs_off:04x}, len {field['length']})"
            )
        else:
            lines.append(f"  {field['name']}: <not found>")

    lines.extend([
        "",
        f"ASCII: {_ascii(raw_vol)}",
        f"Hex:   {raw_vol.hex()}",
    ])
    return "\n".join(lines) + "\n"


def main():
    if len(sys.argv) < 2:
        print("usage: extract_labels.py <in.brm> [out.txt]")
        sys.exit(1)
    text = format_labels(sys.argv[1])
    if len(sys.argv) >= 3:
        with open(sys.argv[2], "w") as f:
            f.write(text)
        print("extracted labels", sys.argv[1], "->", sys.argv[2])
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
