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

The internal 8192 bytes split into 128 sectors of 64 bytes:

- Sector `0` (`0x0000`): all zero.
- Sectors `1..56` (`0x0040..0x0e3f`): **4 save slots × 14 sectors (896 bytes each)**:
  - Slot 1: sectors `1..14` (`0x0040..0x03bf`)
  - Slot 2: sectors `15..28` (`0x03c0..0x073f`)
  - Slot 3: sectors `29..42` (`0x0740..0x0abf`)
  - Slot 4: sectors `43..56` (`0x0ac0..0x0e3f`)
- Sectors `57..124` (`0x0e40..0x1f3f`): all zero across all four samples.
- Sectors `125..126` (`0x1f40..0x1fbf`): non-zero, varying across samples (located directly below the volume label).
- Sector `127` (`0x1fc0`): Sega CD volume-label sector.

*(An earlier draft treated sectors `55..126` as empty padding; checking all four samples showed `55..56` finish Slot 4 and `125..126` are non-zero.)*

## 5. Mapping fields and ruling out noise

### Determinism / noise check
Parsing and repacking `SNATCHER.brm.act1` twice in sequence (`parse -> pack -> parse -> pack`) produces byte-identical `.brm` files and identical JSON, ruling out parser/packer nondeterminism. All 45 varying sectors come from the original save files themselves.

### Compression probes (dead end)
The game-state region (`0x0080..0x0dc0`, 3392 bytes) has 4.03 bits/byte entropy and `0x03` accounts for 23.7% of bytes. Three simple `0x03`-based compression probes (`compression_test.py`: RLE count/value, marker + 3 literals, repeat-prev x3) all failed to yield a clean length or recognizable output, so the parser treats those bytes as raw game state rather than inventing field names.

### Strong structural proof: 14-sector slot stride
Two independent checks confirm the fixed 4 × 14-sector layout without needing the emulator:

1. **Repeated +14 sector strides within every file**: Identical non-baseline 64-byte sectors repeat at exact multiples of 14 across slots (e.g., `act1`: `[5, 19]`, `[20, 34, 48]`, `[40, 54]`; `act2`: `[25, 39, 53]`, `[32, 46]`, `[33, 47]`, `[34, 48]`; `act3`: `[4, 18, 32, 46]`, `[33, 47]`, `[34, 48]`; `best`: `[2, 16]`, `[18, 32]`).
2. **`act3` Slot 3 vs Slot 4 (`Readme.txt`: "last save" x2)**: Comparing sectors `29..42` against `43..56` shows **12 of 14 sectors (`slot+2..slot+13`, 768/896 bytes) are byte-identical**. Only `slot+0` and `slot+1` differ (43 and 47 bytes), showing the first two sectors of a slot carry per-save changing data even at the same story point.

### Shared baseline sector and equivalence classes
A single 64-byte baseline pattern (starting `0000000000000000 030303 0000 030303...`, 27 non-zero bytes) appears at `slot+2`, `slot+12`, and `slot+13` in every slot of every file (`3, 13, 14, 17, 26, 27, 28, 31, 41, 42, 45, 55, 56`) plus unused regions inside individual slots.

Grouping all 45 variable sectors by equality pattern across `(act1, act2, act3, best)`:

- `ABCD` (all distinct): 25 sectors — `[1, 4, 5, 6, 7, 8, 9, 10, 11, 15, 16, 18, 19, 20, 21, 29, 30, 33, 34, 43, 47, 48, 49, 50, 51]`
- `ABCC` (`act3 == best`): 5 sectors — `[35, 36, 37, 38, 39]` (all equal to the baseline `sec3` pattern, not copied story bytes)
- `ABBC` (`act2 == act3`): 4 sectors — `[32, 46, 54, 125]`
- `ABAC` (`act1 == act3`): 3 sectors — `[12, 22, 24]`
- `AAAB` (`best` differs): 2 sectors — `[23, 126]`
- `ABAA` (`act2` differs): 2 sectors — `[52, 53]`
- `ABBB` (`act1` differs): 2 sectors — `[2, 40]`
- `ABAB` (`act1 == act3`, `act2 == best`): 1 sector — `[25]`
- `ABCA` (`act1 == best`): 1 sector — `[44]`

Pairwise diffs across the 8192-byte internal RAM range from 36 sectors / 1862 bytes (`act3` vs `best`) to 43 sectors / 2201 bytes (`act1` vs `act2`).

An earlier note claimed `best` directly reused story sectors from `act1`/`act2`/`act3`; checking against the baseline pattern shows most overlaps (`35..39`, `52..53`, `40`) are shared baseline sectors, and full 14-sector slot comparisons against matching `Readme.txt` descriptions (`best` slot 2 vs `act2` slot 1, etc.) still differ by 455–588/896 bytes. That means while the 4 × 14-sector container layout is solid, mapping individual plot-point fields requires live emulator testing.

## 6. Endianness, checksums, padding

No trailing checksum or CRC was found in the file: the last sector is the volume
label, and sectors `57..124` plus the 64 KB cartridge tail are all zero. The backup-RAM
container itself has no checksum field. Values appear to be stored little-endian where
multi-byte, but most fields are single-byte, so endianness could not be
confirmed without the original program.

## 7. Parser and inspection CLI

`snatcher.py` provides four commands:

- `snatcher.py parse <in.brm> <out.json>` writes a structured JSON document with typed regions (`empty_prefix`, `save_header`, `save_data`, `empty_padding`, `volume_label`) plus all 128 raw sectors so the packer can round-trip.
- `snatcher.py pack <in.json> <out.brm>` rebuilds the exact 73728-byte image from the JSON.
- `snatcher.py diff <a.brm> <b.brm>` compares two saves sector by sector and prints changed offsets, byte counts, and percentages.
- `snatcher.py hexdump <in.brm> [out.txt]` prints (or writes) a hex + ASCII dump of the game-state region (`0x0080..0x0dc0`).

## 8. Packer (inverse)

`snatcher.py pack <in.json> <out.brm>` rebuilds the exact byte stream from the
JSON, validating sector indices and lengths and preserving zero padding and the
volume-label sector.

## 9. Verification

`test_roundtrip.py` parses and repacks all four samples and asserts byte-for-byte
equality against the originals, checks the expected parsed regions, and verifies
that truncated input files fail validation. All tests pass. This proves the
parser/packer pair is lossless and deterministic. It does **not** prove the
modified output is accepted by the game—no Sega CD emulator or game disc is
available in this environment, so live emulator testing remains the final check.

## 10. Limitations / what tripped me up

- The inner save-slot bytes have not yet been decoded into named story/progress fields; field-level naming needs the game running in an emulator or a format spec.
- The `0x03` control-byte compression hypothesis failed; documented in `compression_test.py`.
- `slot+0` and `slot+1` differ even between `act3`'s two "last save" slots, and `best` does not share exact slot bytes with matching points in `act2`/`act3` — so per-slot header/encoding details are still open.
- Sectors `125` and `126` (directly below the volume label) are non-zero and vary across saves, and sectors `55..56` belong to Slot 4 rather than empty padding.
- The Sega CD backup-RAM container format itself is documented (volume labels at `0x1fc0`), so the real mystery is the internal Snatcher slot layout.
- Endianness of the 4-byte header seed could not be confirmed without an emulator.

## Files

- `snatcher.py` — parser, packer, sector diff, and game-state hex dump CLI.
- `analyze.py` — sector variability, pairwise diff, `'best'` reuse, and entropy report across the four samples.
- `compression_test.py` — probes testing (and rejecting) three `0x03`-based compression hypotheses.
- `extract_labels.py` — extracts Sega CD volume-label fields from sector 127 into readable text.
- `test_roundtrip.py` — unit tests covering byte-identical round-tripping on all four samples, region checks, and input size validation.
- `samples/snatcher/` — the four Snatcher `.brm` input saves, original `Readme.txt`, and `snatcher-save.frm`.
