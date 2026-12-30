#!/usr/bin/env python3
"""Unit tests for the Snatcher parser/packer round-trip."""
import hashlib
import json
import os
import subprocess
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
SAMPLES = os.path.join(BASE, "samples", "snatcher")
NAMES = ["act1", "act2", "act3", "best"]


class TestRoundTrip(unittest.TestCase):
    def test_parse_pack_byte_identical(self):
        for name in NAMES:
            src = os.path.join(SAMPLES, f"SNATCHER.brm.{name}")
            js = os.path.join("/tmp/scratchpad", f"{name}.test.json")
            out = os.path.join("/tmp/scratchpad", f"{name}.test.brm")
            os.makedirs("/tmp/scratchpad", exist_ok=True)

            subprocess.run(
                [sys.executable, os.path.join(BASE, "snatcher.py"), "parse", src, js],
                check=True,
            )
            subprocess.run(
                [sys.executable, os.path.join(BASE, "snatcher.py"), "pack", js, out],
                check=True,
            )

            with open(src, "rb") as f:
                original = f.read()
            with open(out, "rb") as f:
                repacked = f.read()
            self.assertEqual(
                original,
                repacked,
                msg=f"{name}: round-trip mismatch "
                f"({hashlib.sha256(original).hexdigest()[:12]} vs "
                f"{hashlib.sha256(repacked).hexdigest()[:12]})",
            )

    def test_regions_present(self):
        name = "act1"
        src = os.path.join(SAMPLES, f"SNATCHER.brm.{name}")
        js = os.path.join("/tmp/scratchpad", f"{name}.regions.json")
        os.makedirs("/tmp/scratchpad", exist_ok=True)
        subprocess.run(
            [sys.executable, os.path.join(BASE, "snatcher.py"), "parse", src, js],
            check=True,
        )
        with open(js) as f:
            obj = json.load(f)
        region_names = [r["name"] for r in obj["regions"]]
        self.assertEqual(
            region_names,
            ["empty_prefix", "save_header", "save_data", "empty_padding", "volume_label"],
        )
        self.assertEqual(obj["regions"][2]["type"], "raw_game_state")
        self.assertEqual(obj["regions"][4]["fields"][0]["value"], "SEGA_CD_ROM")

    def test_file_size_validation(self):
        # A truncated file must raise
        bad = os.path.join("/tmp/scratchpad", "bad.brm")
        os.makedirs("/tmp/scratchpad", exist_ok=True)
        with open(bad, "wb") as f:
            f.write(b"\x00" * 100)
        import subprocess as sp
        result = sp.run(
            [sys.executable, os.path.join(BASE, "snatcher.py"), "parse", bad,
             os.path.join("/tmp/scratchpad", "bad.json")],
            capture_output=True,
        )
        self.assertNotEqual(result.returncode, 0)


if __name__ == "__main__":
    unittest.main()
