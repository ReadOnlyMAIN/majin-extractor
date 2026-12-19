"""Check CHR300 source track provenance independently of baked GLB keys."""
from pathlib import Path
import struct
import unittest

from tools.conversion.motion.package import parse_motion_package
from tools.conversion.motion.pose import decode_transform_clip

SOURCE = (Path(__file__).resolve().parents[1] /
          "game_files/decompressed/KB/motionPackage/chr300/BigEndian/chr300")


@unittest.skipUnless(SOURCE.is_file(), "Local CHR300 package required")
class Chr300MotionTest(unittest.TestCase):
    def test_source_groups(self):
        raw = SOURCE.read_bytes()
        package = parse_motion_package(SOURCE)
        skeleton = package.skeleton
        self.assertEqual(list(skeleton.bone_ids[8:32]), list(range(222, 246)))
        self.assertEqual(len(package.curve_blocks), 150)
        for block in package.curve_blocks:
            # Read each descriptor as an octal digit from the physical slot.
            # Do not use the production unpacker or layout parser as the oracle.
            start = 128 + struct.unpack_from(">I", raw, 132 + 4 * block.slot_index)[0]
            count = struct.unpack_from(">H", raw, start)[0]
            digits = "".join(
                f"{int.from_bytes(raw[i:i + 3], 'big'):08o}"[::-1]
                for i in range(start + 4, start + 4 + 3 * ((count + 7) // 8), 3)
            )
            cursor = 2
            expected = {"translation": [], "rotation": [], "scale": []}
            for joint, bone_id in enumerate(skeleton.bone_ids):
                for path in expected:
                    if joint == 0 and path == "scale":
                        continue
                    if digits[cursor] == "1":
                        cursor += 1
                    else:
                        self.assertNotIn("1", digits[cursor:cursor + 3])
                        expected[path].append(bone_id)
                        cursor += 3
            self.assertEqual(cursor, count)
            for ids in expected.values():
                self.assertTrue(set(ids).isdisjoint(range(222, 246)))
            clip = decode_transform_clip(package, block, ik_mode="off")
            self.assertEqual(clip["explicit_bone_ids"], expected)

    def test_secondary_controls(self):
        from tools.conversion.motion.package import decode_rig_controls, parse_rig_controls
        package = parse_motion_package(SOURCE)
        result = decode_rig_controls(package.rig_controls, package.skeleton)
        self.assertEqual(result["angles_degrees"],
                         [-25, 25, 1, -20, 20, -10, 15, 3, -20, 20, -20, 20, 5])
        self.assertEqual(result["trailing_hex"], "ff0000")
        ops = result["operations"]
        self.assertEqual([o["target_index"] for o in ops],
                         [32, 36, 38, 41, 42, 45, 47, 50, 51, 52, 53, 55, 57, 60, 61])
        self.assertEqual([o["gain"] for o in ops],
                         [.5, -.5, .5, .5, .5, -.5, -.5, -1, .5, .5, .5, -.5, -.5, -1, .5])
        self.assertEqual(ops[0]["source_ids"], [11])
        self.assertTrue(all(o["operation"] for o in ops))
        raw = bytes([1, 1, 36, 255, 35, 255]) + package.rig_controls.marker
        self.assertEqual(parse_rig_controls(raw).records, [raw[1:5]])

    def test_original_parameters(self):
        from tools.research.chr300_tentacle_inspect import inspect
        elf = SOURCE.parents[6] / "output/research/motion-names/EBOOT.elf"
        if not elf.exists():
            self.skipTest("Local PS3 executable required")
        report = inspect(elf, SOURCE)
        self.assertEqual([p["count_flags"] for p in report["pieces"]], [135, 6, 6, 6])
        self.assertEqual([p["phase_rate_deg"] for p in report["pieces"]], [-20, -15, -25, -15])
        self.assertEqual(report["length_squared_slack"], 2)
        self.assertEqual(report["length_refresh_updates"], 60)
        self.assertEqual(report["phase_modulus_deg"], 360)
