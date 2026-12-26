"""Small CPU-only regression checks for the texture pack builder."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

import production
import webp_assets


class PackTests(unittest.TestCase):
    def test_normal_vectors_and_alpha(self):
        src = Image.new("RGBA", (2, 1))
        src.putdata([(255, 128, 128, 0), (128, 128, 255, 255)])
        result = production.corrected_normal(src, src.convert("RGB").resize((8, 4)), 0.9, 4)
        vectors = np.asarray(result)[:, :, :3].astype(float) / 127.5 - 1
        self.assertLess(np.abs(np.linalg.norm(vectors, axis=2) - 1).max(), 0.007)
        self.assertEqual(result.getchannel("A").getextrema(), (0, 255))

    def test_recipes_and_resolution_cap(self):
        row = dict(id=29, size=[512, 512], uses=[dict(role="color")], sha256="test")
        self.assertEqual(production.recipe(row, 2, 4096)[1], production.SWIN)
        row.update(id=0, size=[2048, 2048])
        self.assertEqual(production.recipe(row, 4, 4096), production.recipe(row, 2, 4096))
        self.assertEqual(production.recipe(row, 4, 8192)[0], 4)
        self.assertIn("x2plus", production.recipe(row, 2, 4096)[1])

    def test_webp_and_corrupt_cache(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            src = Image.new("RGBA", (4, 4), (42, 153, 249, 128))
            src.putpixel((0, 0), (45, 50, 250, 0))
            path = root / "example.png"
            production.save(src, path)
            with patch.object(webp_assets, "CACHE", root):
                for vector in [True, False]:
                    asset = webp_assets.encode((path, vector))
                    self.assertTrue(production.valid(asset))
                    asset.write_bytes(b"damaged")
                    self.assertFalse(production.valid(asset))
                    self.assertTrue(production.valid(webp_assets.encode((path, vector))))


if __name__ == "__main__":
    unittest.main()
