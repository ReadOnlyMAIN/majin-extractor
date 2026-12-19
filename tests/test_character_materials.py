"""Regression cases for the fixed PS3 character material layout."""
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.conversion.ddm import materials
from tools.conversion.texture_import import configure_cutout_mipmaps


def counted(text):
    return struct.pack(">I", len(text) + 1) + text.encode("ascii") + b"\0"


def record(mode=1, key=0x0084737F, value=0.1, exponent=1000, rig=False):
    slots = [""] * 4 if rig else ["model_c", "", "model_n_01", "model_f_01"]
    block = bytes(44) if rig else struct.pack(
        ">5fI5f", 1, 1, 1, value, 0, 2, 0.4, 0.38, 0.34, 0, exponent
    )
    return (counted("unnamed") + b"".join(counted(s) + bytes(32) for s in slots)
            + bytes(11) + struct.pack(">BII", mode, key, 2) + block + bytes(104))


def parse(*records):
    data = struct.pack(">I", len(records)) + b"".join(records)
    return materials.parse_character_materials(data, len(data), len(records))


class CharacterMaterialTests(unittest.TestCase):
    def test_fixed_offsets_are_independent_of_phong_validation(self):
        hair, rig, tar, unknown = parse(
            record(), record(rig=True), record(2, 0x00A47367, 6.5, 32),
            record(4, 0x00807337, 1.0, 64),
        )
        self.assertEqual(hair["phong"]["shininess"], 1000)
        self.assertEqual(hair["render_state"]["mode"], "alpha_scissor")
        self.assertEqual(hair["parameter_words"][5], 2)
        self.assertAlmostEqual(hair["pbr_estimate"]["roughness"], 0.240281325)
        self.assertIsNone(rig["phong"])
        self.assertEqual(rig["texture_references"], [])
        self.assertEqual(tar["phong"]["parameter_3"], 6.5)
        self.assertEqual(tar["phong"]["shininess"], 32)
        self.assertEqual(tar["render_state"]["shader_key"], "0x00a47367")
        self.assertEqual(unknown["render_state"]["mode"], "unknown")
        self.assertEqual(unknown["render_state"]["mode_value"], 4)
        self.assertEqual(unknown["render_state"]["shader_key"], "0x00807337")

    def test_truncated_record_does_not_match(self):
        self.assertEqual(parse(record()[:-1]), [])

    def test_sampler_hole_preserves_normal_and_reflection_positions(self):
        items = parse(record())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(materials, "resolve_texture_path", side_effect=lambda n, *args: root / n), \
                    patch.object(materials, "convert_xet_texture", return_value={"content": {}}):
                materials.resolve_material_textures(items, root / "model", root)
        self.assertEqual([(t["slot"], t["role"]) for t in items[0]["textures"]],
                         [(0, "diffuse"), (2, "normal"), (3, "matcap")])

    def test_cutouts_keep_uid_and_skip_blended_atlases(self):
        def binding(mode, path):
            return {"uniforms": {"base_texture": path}, "render_state": {"mode": mode}}

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            sidecar = root / "hair.png.import"
            sidecar.write_text('[remap]\nuid="uid://example"\n[params]\nmipmaps/generate=false\n')
            entries = [binding("alpha_scissor", "hair.png"),
                       binding("alpha_scissor", "mixed.png"), binding("alpha_blend", "mixed.png")]
            configure_cutout_mipmaps(root, entries)
            content = sidecar.read_text()
            configure_cutout_mipmaps(root, entries)
            self.assertEqual(content, sidecar.read_text())
            self.assertIn('uid="uid://example"', content)
            self.assertIn("mipmaps/preserve_alpha_test_coverage=true", content)
            self.assertIn("mipmaps/generate=true", content)
            self.assertFalse((root / "mixed.png.import").exists())

    def test_standalone_tar_selects_hybrid_and_binds_only_available_global(self):
        import json
        from tools.conversion.godot_export import write_godot_material_assets

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "chara" / "model"
            item, = parse(record(0, 0x00A0737D, 0.5, 20))
            item.update(standalone_tar=True, textures=[])
            item["parameter_words"][15] = 1

            def export():
                result = write_godot_material_assets(out, [item], {}, asset_kind="character")
                return json.loads((out / result["manifest"]).read_text())["materials"][0]

            without_wave = export()
            self.assertEqual(without_wave["scalars"]["tar_variant"], 2)
            self.assertNotIn("tar_normal_texture", without_wave["uniforms"])
            wave = root / "tar_globals/waterwave_n2.png"
            wave.parent.mkdir()
            wave.touch()
            with_wave = export()
            self.assertEqual((out / with_wave["uniforms"]["tar_normal_texture"]).resolve(), wave)
            self.assertTrue(with_wave["switches"]["use_tar_normal_texture"])
            self.assertEqual(with_wave["scalars"]["tar_flow_speed"], 0.006)
            item["standalone_tar"] = False
            self.assertNotIn("tar_variant", export()["scalars"])
