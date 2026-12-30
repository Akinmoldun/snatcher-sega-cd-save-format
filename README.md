# Snatcher (Sega CD) Save Format — Reverse Engineering

A mystery-file-format exercise following the standard 10-step roadmap. Target: the
save files shipped with the Snatcher saved-game collection (Sega CD, Konami, 1994).

## 1. Target

Snatcher stores its progress in the Sega CD backup RAM. The collection ships four
files (`SNATCHER.brm.act1..act3`, `SNATCHER.brm.best`), each a raw dump of the
backup RAM. Each file holds four save slots, so the set gives four distinct
snapshots of game state at known points (start of act 1..3, "best of").

- Size: 73728 bytes each (9 x 8192). Only the first 8192 bytes (internal RAM)
  are used; the remaining 65536 bytes are all zero.
- No DRM, no encryption at the container level. The inner game state is a plain
  binary blob.

## 2. Samples

| File | Slots (per readme) |
|---|---|
| `SNATCHER.brm.act1` | factory / Junker HQ / Plato's Cavern / Nielsen Apt |
| `SNATCHER.brm.act2` | start act 2 / home shower / Queens Hospital / Nielsen taxi |
| `SNATCHER.brm.act3` | start act 3 / Turbocycle / last save (x2) |
| `SNATCHER.brm.best` | Neo Kobe Pizza / start act 2 / start act 3 / last save |

## 3. First look

- `file` reports `data` (no magic). Size is fixed (73728).
- Only the first 8192-byte block is non-zero; the rest is empty backup-RAM
  cartridge space.
- ASCII strings found: `SEGA_CD_ROM`, `RAM_CARTRIDGE___`, `0___________`,
  `3___________`. These are the Sega CD volume labels in the last 64 bytes of
  the internal RAM block (offset 0x1fc0).
- Byte 0x03 is the dominant non-zero filler (hundreds of occurrences) — a
  separator / empty-cell marker in the backup-RAM layout.

## 4. Structure

The internal 8192 bytes split into 128 sectors of 64 bytes. Sector 127
(offset 0x1fc0) is the volume-label sector. Sectors 0..54 (0x0000..0x0dc0)
hold the Snatcher save data; sectors 55..126 are empty (all zero).

## 5. Mapping fields by diffing

Diffing the four samples byte-by-byte shows 45 of 128 sectors vary. A closer
look at the change density per sector shows that most of those sectors are
70-98% different between act1 and act2. The game-state region (0x0080..0x0dc0,
3392 bytes) has 4.03 bits/byte entropy and 0x03 makes up 23.7% of its bytes.

I suspected compression (0x03 as a control byte) and tested three schemes
(RLE count/value, marker + 3 literals, repeat-prev). None produced a clean
length or recognizable output (see `compression_test.py`). Run-length analysis
shows 2139 runs, mostly 1-3 bytes long, with 0x00 at 38% and 0x03 at 24%.
This looks like raw tile/map data with a small alphabet, not a compressed
stream. 0x03 is a common tile value, not a control byte.

So the inner game-state bytes are raw game state (likely screen/map data), not
mappable named fields. The parser classifies each sector by type instead of
inventing field names: empty, header (4-byte seed + 60 bytes),
compressed_blob (kept as the type name for compatibility, but it is raw),
empty_padding, volume_label.

The composite file `best` reuses sub-regions from `act1`/`act2`/`act3`
(sectors 44, 25, 35-39), confirming the layout is fixed and sectors can be
swapped between save slots.

## 6. Endianness, checksums, padding

No trailing checksum or CRC was found in the file: the last sector is the volume
label, and the bytes after the save data are all zero. The backup-RAM container
itself has no checksum field. Values appear to be stored little-endian where
multi-byte, but most fields are single-byte, so endianness could not be
confirmed without the original program.

## 7. Parser

`snatcher.py parse <in.brm> <out.json>` reads the file and writes a structured
JSON document with typed regions:
- `empty_prefix` (64 bytes, all zero)
- `save_header` (64 bytes): a 4-byte seed (emitted as uint32, little and big
  endian) plus 60 bytes of header body
- `save_data` (3392 bytes): the compressed game-state blob
- `empty_padding` (4608 bytes, all zero)
- `volume_label` (64 bytes): `internal_label` ("SEGA_CD_ROM") and
  `cartridge_label` ("RAM_CARTRIDGE___")

The raw 128 sectors are also kept in the JSON so the packer can round-trip.

## 8. Packer (inverse)

`snatcher.py pack <in.json> <out.brm>` rebuilds the exact byte stream from the
JSON, including the volume-label sector and zero padding.

## 9. Verification

`roundtrip.py` parses and repacks all four samples and compares bytes to the
originals — all four pass (byte-identical). This proves the parser/packer pair
is internally consistent. I could not load the result back into the original
program or an emulator (no Sega CD emulator is available in this environment),
so the "accepted by the original program" check from the roadmap could not be
performed; round-trip byte equality is the available proof.

## 10. Limitations / what tripped me up

- The inner game-state bytes are raw game state (likely screen/map data), not
  named fields. Field-level naming would need the game running or a spec.
- The 0x03 control-byte hypothesis was wrong; documented in
  `compression_test.py`.
- The Sega CD backup-RAM container format itself is documented (volume labels
  at 0x1fc0), so the real "mystery" here is the Snatcher save-slot layout,
  not the container.
- Endianness of the 4-byte header seed could not be confirmed (no emulator).

## Files

- `snatcher.py` — parser + packer (CLI).
- `analyze.py` — diff analysis across the four samples.
- `roundtrip.py` — round-trip verification.
- `samples/snatcher/` — the four input saves.
