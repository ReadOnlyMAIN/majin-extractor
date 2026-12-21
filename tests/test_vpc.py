"""Regression checks for the PS3 SQB directory and loading tracks."""

import json
import tempfile
import unittest
from pathlib import Path

from tools.conversion.loading_motion import export_effect
from tools.conversion.menu_effects import SOURCE, texture_index
from tools.conversion.vpc import decode_sequence, sequences


class InvalidBankTest(unittest.TestCase):
    def test_truncated(self):
        with self.assertRaises(ValueError):
            list(sequences(bytes(128) + b"ps3m"))
        with self.assertRaises(ValueError):
            decode_sequence(b"sqb " + bytes(4) + (12).to_bytes(4, "big"), [])


@unittest.skipUnless((SOURCE / "kb_common.vpc").exists(), "Requires local VFX banks")
class CommonBankTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bank = (SOURCE / "kb_common.vpc").read_bytes()

    def test_all_sequences(self):
        count = 0
        for _, seq in sequences(self.bank):
            json.dumps(seq, allow_nan=False)
            count += 1
        self.assertEqual(count, 382)
        with self.assertRaises(ValueError):
            list(sequences(self.bank, [65536]))

    def test_loading_variants(self):
        variants = dict(sequences(self.bank, [1620, 1657, 1658]))
        for effect, rgb in [(1620, [255, 170, 0]), (1657, [0, 169, 255]), (1658, [255, 85, 0])]:
            seq = variants[effect]
            halo = seq["nodes"][-1]
            self.assertEqual(seq["shapes"][halo["shape"]]["texture"], 1042)
            self.assertEqual(seq["nodes"][halo["parent"]]["position"], (1120, 110, 0))
            self.assertEqual(len(halo["keys"]), 61)
            self.assertEqual(halo["keys"][10][:3], rgb)
            self.assertEqual(halo["loop_hint"], (10, 50))
        gold = variants[1620]["nodes"]
        self.assertEqual(gold[13]["keys"][0], [255, 197, 51, 101, 7.2578125, 0])
        self.assertEqual(gold[15]["keys"][0], [255, 214, 127, 180, 4, 0])

    def test_godot_export_from_json(self):
        seq = next(sequences(self.bank, [1620]))[1]
        textures, _ = texture_index(self.bank)
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            export_effect(json.loads(json.dumps(seq)), (SOURCE / "kb_common.vtg").read_bytes(),
                          textures, output)
            scene = (output / "effect.tscn").read_text()
            self.assertEqual(scene.count("PackedColorArray"), 4)
            self.assertIn("region_rect = Rect2(7, 7, 115, 115)", scene)
            for name in ("halo", "dust", "mote", "sparkle"):
                self.assertTrue((output / f"{name}.png").exists())
