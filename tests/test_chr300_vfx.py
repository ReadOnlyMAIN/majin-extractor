"""Regression checks for the original CHR300 VFX banks and opaque tar material."""
import json
from pathlib import Path
import tempfile
import unittest

from tools.conversion.character_vfx import attachments
from tools.conversion.chr300_vfx import eye_layers
from tools.conversion.godot_export import write_godot_material_assets
from tools.conversion.map_vfx import surface_textures
from tools.conversion.menu_effects import SOURCE

KB = Path("game_files/decompressed/KB")


class Chr300VfxTests(unittest.TestCase):
    def test_opaque_tar_keeps_source_slots_without_baking_reflections(self):
        item = dict(index=0, name="tar", standalone_tar=True, tar_model_space=True,
                    runtime_tar_flow=True, parameter_words=[0] * 37,
                    texture_slots=["chr300_c01", "", "chr300_n01", "chr300_f"],
                    render_state=dict(shader_key="0x00a47367", mode="opaque"),
                    textures=[dict(role="matcap", output="textures/chr300_f.png")])
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            write_godot_material_assets(path, [item], {}, asset_kind="character")
            data = json.loads((path / "materials/material_bindings.json").read_text())
            tar, = data["materials"]
            self.assertTrue(tar["shader"].endswith("/chr300_tar.gdshader"))
            self.assertEqual(tar["texture_slots"][-1], "chr300_f")
            self.assertNotIn("env_sphere_texture", tar["uniforms"])
            self.assertEqual(tar["vectors"]["mat_param1"], [0.5, 0, 1, -1])

    def test_surface_textures_need_their_enable_byte(self):
        raw = bytearray(276)
        raw[240:242] = 1, 10
        slots = {"1": 69, "10": 77}
        self.assertEqual(surface_textures(raw, slots), dict(highlight=None, normal=None))
        raw[269], raw[274] = 3, 2
        self.assertEqual(surface_textures(raw, slots), dict(highlight=77, normal=69))

    def test_missing_attachments_are_rejected(self):
        with self.assertRaises(ValueError):
            attachments(bytes(128))

    @unittest.skipUnless((KB / "effect/chr300").is_file() and (SOURCE / "kb_common.vpc").is_file()
                         and (KB / "vfx/kb_enm300.resource_5e36d32b").is_file(), "Local PS3 assets required")
    def test_local_effects(self):
        records = attachments((KB / "effect/chr300").read_bytes())
        self.assertEqual([r["joint"] for r in records if r["effect"] == 139], [2, 230, 64, 66, 110])
        self.assertEqual([r["joint"] for r in records if r["effect"] in (900, 901)],
                         [220, 64, 2, 65, 67, 210, 206, 217, 208])
        self.assertEqual({tuple(r["offset"]) for r in records if r["effect"] == 900}, {(0, -200, 0)})
        layers = eye_layers((KB / "vfx/kb_enm300.resource_5e36d32b").read_bytes())
        self.assertEqual(layers.getpixel((3, 0)), (50, 40, 200, 221))
        self.assertEqual(layers.getpixel((3, 1)), (60, 0, 10, 221))
