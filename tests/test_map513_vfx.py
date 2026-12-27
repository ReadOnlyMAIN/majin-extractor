"""Castle VFX extraction and scene integration checks."""

import json
import math
import tempfile
import unittest
from pathlib import Path

from tools.conversion.map513_vfx import extract, integrate, layers, placements, slots
from tools.conversion.map_vfx import basis, blend_mode

ROOT = Path("game_files")


class SceneTest(unittest.TestCase):
    def test_patch_once(self):
        scene = ('[gd_scene format=3]\n[ext_resource type="Script" id="1"]\n'
                 '[node name="Map513" type="Node3D" parent="."]\n'
                 '[node name="WallsAndFloor" type="StaticBody3D" parent="Map513"]\n')
        updated = integrate(scene)
        self.assertEqual(integrate(updated), updated)
        self.assertEqual(updated.count('parent="Map513" instance=ExtResource("map_vfx")'), 1)
        with self.assertRaises(ValueError):
            integrate("")

    def test_blend_modes(self):
        self.assertEqual([blend_mode([m, 0, 0]) for m in (0, 3, 4)], ["mix", "mix", "add"])
        self.assertEqual(blend_mode([2, 2, 1]), "add")
        with self.assertRaises(ValueError):
            blend_mode([5, 0, 0])

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            placements(b"invalid")
        with self.assertRaises(ValueError):
            slots(bytes(16), 0, [1])


@unittest.skipUnless((ROOT / "decompressed/KB/data/map/map0513/effect").is_file(),
                     "Requires local map513 files")
class CastleTest(unittest.TestCase):
    def test_original_banks(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            extract(ROOT, out)
            payload = json.loads((out / "source.json").read_text())
            self.assertEqual(len(payload["effects"]), 12)
            self.assertEqual(len(payload["models"]), 12)
            self.assertEqual(payload["effects"]["1782"]["texture_slots"], {"1": 3, "3": 17, "4": 202})
            self.assertEqual(payload["groups"][2]["effects"], [1782, 1827, 1828, 1831])
            skipped = []
            items = list(layers(payload, skipped))
            self.assertEqual(len(items), 161)
            self.assertEqual(sum(layer["count"] for layer in items), 807)
            self.assertEqual(sorted(s["reason"] for s in skipped),
                             ["never emits"] + ["screen distortion pass"] * 12)
            for layer in items:
                self.assertTrue((out / f'{layer["texture"]}.png').is_file())
                self.assertEqual(len(layer["keys"]), layer["duration"] + 1)
                self.assertGreater(max(k[3] for k in layer["keys"]), 0)
            flames = [a for a in items if a["texture"] == 17 and a["duration"] == 24]
            self.assertEqual(len(flames), 11)
            flame = flames[0]
            # The flame is drawn after the dark body of the same torch.
            body = next(a for a in items if a["effect"] == 1782 and a["node"] == 3)
            self.assertEqual((body["priority"], flame["priority"]), (1, 3))
            self.assertEqual(flame["position"], [-6768, 485, -7955])
            self.assertEqual(flame["keys"][12][:4], [254, 254, 254, 255])
            self.assertEqual((flame["frames"], flame["billboard"], flame["axes"]), (32, 1, 2))
            self.assertEqual((flame["speed"], flame["speed_range"]), (2, 1))
            # Two linear scale channels, a constant yaw and a sampled roll.
            self.assertAlmostEqual(flame["keys"][12][4], 2.6875, places=5)
            self.assertAlmostEqual(flame["keys"][12][5], 4.25, places=5)
            self.assertAlmostEqual(flame["keys"][12][9], math.pi / 2, places=5)
            self.assertEqual(flame["keys"][12][10], 0.351806640625)
            # Scale mode 5 keeps the three tracks apart. Each flame also draws a
            # random width at birth and may mirror its yaw and roll.
            self.assertEqual(flame["keys"][12][6], 1)
            self.assertEqual(flame["spawn"]["scale"], [0.5, 0, 0])
            self.assertAlmostEqual(flame["spawn"]["rotation"][2], math.tau, places=5)
            self.assertEqual((flame["spawn"]["flip"], flame["spawn"]["uv_flip"],
                              flame["spawn"]["scale_first"]), (6, 3, False))
            # The torch transform points the emitter forward axis up.
            self.assertAlmostEqual(basis(flame["rotation"])[1][2], 1, places=5)
            # Drips fall from the ceiling to the water before they expire.
            drip = next(a for a in items if a["texture"] == 1380)
            self.assertEqual((drip["billboard"], drip["align"]), (3, 2))
            self.assertLess(drip["keys"][-1][11], -11.5)
            # Tar stream on two crossed quads: mode 3 keeps both widths equal.
            tar = {a["node"]: a for a in items if a["effect"] == 1689}
            stream = tar[5]
            self.assertEqual(stream["keys"][30][4], stream["keys"][30][6])
            self.assertEqual((stream["spawn"]["scale_mode"], stream["billboard"], stream["axes"]), (3, 5, 6))
            self.assertAlmostEqual(stream["spawn"]["scale"][0], 0.1, places=5)
            self.assertAlmostEqual(stream["spawn"]["rotation"][1], math.tau, places=5)
            self.assertEqual(stream["life"], 60 + 60)
            # The hanging strands never die, the falling ones fade and are reborn.
            self.assertEqual([tar[n]["persistent"] for n in (15, 17, 22, 35, 37)], [True] * 5)
            self.assertFalse(stream["persistent"])
            self.assertEqual(tar[15]["loop"], [0, 60])
            # The puddle splash is born with its puddle, at the same point.
            puddle, splash = tar[31], tar[33]
            self.assertEqual(splash["parent"]["seed_node"], 31)
            self.assertEqual((splash["period"], splash["count"]), (puddle["period"], puddle["count"]))
            self.assertEqual((splash["texture"], splash["frames"], splash["position"]),
                             (51, 32, puddle["position"]))
            # Changing the extracted controller changes the conversion directly.
            node = payload["effects"]["1782"]["nodes"][7]
            node["tracks"]["appearance"][12][1] = 9.5
            changed = next(a for a in layers(payload) if a["effect"] == 1782 and a["node"] == 7)
            self.assertEqual(changed["keys"][12][4], 9.5)

    @unittest.skipUnless(Path("output/Godot_v4.8-stable_linux.x86_64").exists(), "Requires local Godot 4.8")
    def test_repeatable_export(self):
        from tools.conversion.map513_vfx import CASTLE, remove_placeholders
        from tools.conversion.map_vfx import run

        godot = Path("output/Godot_v4.8-stable_linux.x86_64").resolve()
        scene = Path("levels/castle_opening/castle_opening.tscn")
        original = ('[gd_scene format=3]\n[node name="CastleOpening" type="Node3D"]\n'
                    '[node name="Map513" type="Node3D" parent="."]\n'
                    '[node name="Architecture" parent="Map513" instance=ExtResource("1_map")]\n'
                    '[node name="WallsAndFloor" type="StaticBody3D" parent="Map513"]\n')
        with tempfile.TemporaryDirectory() as folder:
            project = Path(folder)
            (project / scene).parent.mkdir(parents=True)
            (project / scene).write_text(original)
            results = []
            for _ in range(2):
                run(CASTLE, ROOT, project / "extracted", godot, project, scene, "Map513", remove_placeholders)
                results.append({p.relative_to(project): p.read_bytes() for p in project.rglob("*") if p.is_file()})
            self.assertEqual(results[0].keys(), results[1].keys())
            for key, data in results[0].items():
                self.assertTrue(data == results[1][key], str(key))
            self.assertEqual(results[1][scene].count(b'name="MapEffects"'), 1)
            self.assertIn(CASTLE.target / "tracks.res", results[1])
