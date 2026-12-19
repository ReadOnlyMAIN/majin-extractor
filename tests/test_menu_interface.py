"""Integration checks for the local PS3 interface resources."""

import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from tools.conversion.menu_interface import SOURCE, bake


@unittest.skipUnless((SOURCE / "texture/texture_bg").exists(), "Requires local game files")
class MenuInterfaceTest(unittest.TestCase):
    def test_patch_geometry(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            bake(output)
            for name in ("row", "light", "gauge"):
                with self.subTest(name=name), Image.open(output / f"{name}.png") as image:
                    margin, height = (64, 32) if name == "gauge" else (256, 96)
                    self.assertEqual(image.size, (2 * margin + 1, height))
                    self.assertIsNone(ImageChops.difference(image, ImageOps.mirror(image)).getbbox())
                    self.assertIsNotNone(image.crop((margin, 0, margin + 1, height)).getbbox())
            with Image.open(output / "ornament.png") as ornament:
                self.assertEqual(ornament.size, (398, 32))
                self.assertEqual(ornament.tobytes(), ImageOps.mirror(ornament).tobytes())
                alpha = ornament.getchannel("A")
                for x in range(156, 242):
                    self.assertGreater(alpha.crop((x, 0, x + 1, 32)).getextrema()[1], 0)
            with Image.open(output / "light.png") as light:
                self.assertIsNotNone(light.crop((0, 64, 256, 96)).getbbox())
            with Image.open(output / "water.png") as water:
                self.assertEqual(water.size, (1280, 720))
