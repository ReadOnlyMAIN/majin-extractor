import json
import struct
import tempfile
import unittest
from pathlib import Path

from tools.conversion.glb_export import gltf_alpha_mode
from tools.conversion.map_instancing import write_instanced_map


def vertex(x, y, z, uv, color=0xFFFFFFFF):
    return {'position': (x, y, z), 'normal': (0.0, 0.0, 1.0), 'uv': uv, 'color': color}


class MapInstancingTest(unittest.TestCase):
    def test_copies_share_one_asset_placed_by_transforms(self):
        # A fan large enough to be worth instancing, then a rotated and moved copy
        # carrying different baked lighting.
        points = [(0, 0)] + [(100 + i, i * i) for i in range(40)]
        first = [vertex(x, y, 0, (x / 100, y / 100)) for x, y in points]
        second = [vertex(500 - y, x, 0, (x / 100, y / 100), 0x102030FF) for x, y in points]
        triangles = [(0, i, i + 1) for i in range(1, 40)]
        offset = len(points)
        triangles += [tuple(i + offset for i in t) for t in triangles]
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            report = write_instanced_map(
                out, first + second,
                [{'material_index': 0, 'submesh_index': 0, 'triangles': triangles}],
                [{'index': 0, 'name': 'stone'}], 'map000', 0.01)
            self.assertEqual((report['asset_count'], report['instance_count']), (1, 2))
            self.assertEqual(report['stored_triangle_count'], 39)
            scene = (out / 'map000.tscn').read_text()
            self.assertEqual(scene.count('instance=ExtResource("a000")'), 2)
            self.assertTrue((out / 'assets/map000_asset_000.glb').is_file())
            self.assertFalse((out / 'map000.glb').exists())

    def test_alpha_mode_follows_the_render_state(self):
        textures = [{'role': 'diffuse', 'output': 'a.png',
                     'conversion': {'content': {'alpha_min': 0}}}]
        opaque = {'render_state': {'mode': 'opaque'}, 'textures': textures}
        blend = {'render_state': {'mode': 'alpha_blend'}, 'textures': textures}
        self.assertIsNone(gltf_alpha_mode(opaque))
        self.assertEqual(gltf_alpha_mode(blend, True), 'BLEND')
        self.assertIsNone(gltf_alpha_mode({'textures': textures}, True))
        self.assertEqual(gltf_alpha_mode({'textures': textures}), 'MASK')


if __name__ == '__main__':
    unittest.main()
