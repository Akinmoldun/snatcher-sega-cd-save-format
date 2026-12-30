#!/usr/bin/env python3
"""Parser and packer for the Snatcher (Sega CD) backup-RAM save format.

File layout (73728 bytes total = 9 x 8192):
  - bytes 0..8191   : internal backup RAM (8 KB). Only part with data.
  - bytes 8192..73727: empty cartridge space (all zero).
  - Internal RAM = 128 sectors of 64 bytes.
  - Sector 0 (0x0000): empty.
  - Sector 1 (0x0040): save header (4-byte seed + 60 bytes).
  - Sectors 2..54 (0x0080..0x0dbf): save data, raw (uncompressed) game state
    (~4.03 bits/byte entropy). Not plain named fields.
  - Sectors 55..126 (0x0dc0..0x1fbf): empty padding.
  - Sector 127 (0x1fc0): volume labels ("SEGA_CD_ROM", "RAM_CARTRIDGE___").

The parser emits typed regions (with fields where known) plus the raw
sectors so the packer can round-trip byte-for-byte.
"""
import json, sys

SECTOR_SIZE = 64
SECTORS = 128
INTERNAL_SIZE = SECTORS * SECTOR_SIZE       # 8192
TOTAL_SIZE = 9 * INTERNAL_SIZE             # 73728
VOLUME_SECTOR = 127
VOLUME_OFFSET = VOLUME_SECTOR * SECTOR_SIZE  # 0x1fc0
HEADER_OFFSET = 1 * SECTOR_SIZE            # 0x0040
DATA_OFFSET = 2 * SECTOR_SIZE             # 0x0080
DATA_END = 55 * SECTOR_SIZE               # 0x0dc0 (exclusive)
PADDING_OFFSET = DATA_END                 # 0x0dc0
PADDING_END = VOLUME_OFFSET               # 0x1fc0


def _ascii(b):
    return "".join(chr(x) if 32 <= x < 127 else "." for x in b)


def parse(path):
    with open(path, "rb") as f:
        raw = f.read()
    if len(raw) != TOTAL_SIZE:
        raise ValueError(f"expected {TOTAL_SIZE} bytes, got {len(raw)}")
    internal = raw[:INTERNAL_SIZE]

    sectors = []
    for i in range(SECTORS):
        chunk = internal[i * SECTOR_SIZE:(i + 1) * SECTOR_SIZE]
        sectors.append({
            "index": i,
            "offset": i * SECTOR_SIZE,
            "hex": chunk.hex(),
            "ascii": _ascii(chunk),
            "empty": chunk == b"\x00" * SECTOR_SIZE,
        })

    vol = internal[VOLUME_OFFSET:VOLUME_OFFSET + SECTOR_SIZE]
    # volume label fields
    il_pos = vol.find(b"SEGA_CD_ROM")
    cl_pos = vol.find(b"RAM_CARTRIDGE")
    volume_fields = [
        {"name": "internal_label", "type": "string", "offset": il_pos,
         "length": 11 if il_pos >= 0 else 0,
         "value": vol[il_pos:il_pos + 11].decode("ascii") if il_pos >= 0 else None},
        {"name": "cartridge_label", "type": "string", "offset": cl_pos,
         "length": 16 if cl_pos >= 0 else 0,
         "value": vol[cl_pos:cl_pos + 16].decode("ascii") if cl_pos >= 0 else None},
    ]

    header = internal[HEADER_OFFSET:HEADER_OFFSET + SECTOR_SIZE]
    seed = header[:4]
    header_fields = [
        {"name": "seed", "type": "uint32", "offset": 0, "length": 4,
         "raw_hex": seed.hex(), "value_le": int.from_bytes(seed, "little"),
         "value_be": int.from_bytes(seed, "big")},
        {"name": "header_body", "type": "bytes", "offset": 4, "length": 60,
         "hex": header[4:].hex()},
    ]

    data_blob = internal[DATA_OFFSET:DATA_END]

    empty_sectors = [s["index"] for s in sectors if s["empty"]]

    regions = [
        {"name": "empty_prefix", "type": "empty", "offset": 0,
         "length": SECTOR_SIZE, "hex": internal[0:SECTOR_SIZE].hex()},
        {"name": "save_header", "type": "header", "offset": HEADER_OFFSET,
         "length": SECTOR_SIZE, "hex": header.hex(), "fields": header_fields},
        {"name": "save_data", "type": "raw_game_state", "offset": DATA_OFFSET,
         "length": len(data_blob), "hex": data_blob.hex(),
         "encoding": "raw (uncompressed game state, ~4.03 bits/byte)",
         "note": "raw game-state bytes (likely screen/map data); not compressed"},
        {"name": "empty_padding", "type": "empty", "offset": PADDING_OFFSET,
         "length": PADDING_END - PADDING_OFFSET,
         "hex": internal[PADDING_OFFSET:PADDING_END].hex()},
        {"name": "volume_label", "type": "volume_label", "offset": VOLUME_OFFSET,
         "length": SECTOR_SIZE, "hex": vol.hex(), "fields": volume_fields},
    ]

    return {
        "file_size": len(raw),
        "internal_size": INTERNAL_SIZE,
        "sector_size": SECTOR_SIZE,
        "num_sectors": SECTORS,
        "empty_sector_count": len(empty_sectors),
        "empty_sectors": empty_sectors,
        "regions": regions,
        "volume_sector_index": VOLUME_SECTOR,
        "volume_hex": vol.hex(),
        "volume_labels": {"SEGA_CD_ROM": il_pos, "RAM_CARTRIDGE": cl_pos},
        "sectors": sectors,
    }


def pack(obj, path):
    out = bytearray(TOTAL_SIZE)
    for s in obj["sectors"]:
        idx = s["index"]
        if not isinstance(idx, int) or not (0 <= idx < SECTORS):
            raise ValueError(f"sector index out of range: {idx}")
        off = idx * SECTOR_SIZE
        chunk = bytes.fromhex(s["hex"])
        if len(chunk) != SECTOR_SIZE:
            raise ValueError(f"sector {idx}: expected {SECTOR_SIZE} bytes, got {len(chunk)}")
        out[off:off + SECTOR_SIZE] = chunk
    with open(path, "wb") as f:
        f.write(out)


def main():
    if len(sys.argv) < 4:
        print("usage: snatcher.py parse <in.brm> <out.json>  |  snatcher.py pack <in.json> <out.brm>")
        sys.exit(1)
    cmd = sys.argv[1]
    if cmd == "parse":
        obj = parse(sys.argv[2])
        with open(sys.argv[3], "w") as f:
            json.dump(obj, f, indent=1)
        print("parsed", sys.argv[2], "->", sys.argv[3])
    elif cmd == "pack":
        with open(sys.argv[2]) as f:
            obj = json.load(f)
        pack(obj, sys.argv[3])
        print("packed", sys.argv[2], "->", sys.argv[3])
    else:
        print("unknown command", cmd)
        sys.exit(1)


if __name__ == "__main__":
    main()
