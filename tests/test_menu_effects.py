"""Checks for PS3 common effect banks provided with the local project."""

import unittest

from tools.conversion.menu_effects import SOURCE, decode, texture_index


@unittest.skipUnless((SOURCE / "kb_common.vpc").exists(), "Requires local VFX banks")
class MenuEffectsTest(unittest.TestCase):
    def test_texture_references(self):
        textures, effects = texture_index((SOURCE / "kb_common.vpc").read_bytes())
        self.assertEqual(len(effects), 382)
        self.assertEqual(len(textures), 261)
        for key in range(1635, 1640):
            self.assertTrue({1094, 1008, 1012}.issubset(effects[key]))
        bank = (SOURCE / "kb_common.vtg").read_bytes()
        for key in (1094, 1008, 1012, 143):
            tile = decode(bank, textures[key])
            side = 256 if key == 1008 else 128
            self.assertEqual(tile.size, (side, side))
            self.assertIsNotNone(tile.getbbox())
        with self.assertRaises(ValueError):
            decode(bank[:1024], textures[1094])
