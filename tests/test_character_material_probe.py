"""Synthetic controls for the character material audit, independent of game assets."""
import struct
import unittest

from research.character_material_probe import coincident_parts, find_table


def counted(name):
    return struct.pack(">I", len(name) + 1) + name + b"\0"


def record(name, slots, mode, exponent):
    return (
        counted(name)
        + b"".join(counted(slot) + bytes(32) for slot in slots)
        + bytes(11)
        + struct.pack(">BII", mode, 0x0084737F, 2)
        + struct.pack(">11f", 1, 1, 1, 6.5, 0, 0, 1, 1, 1, 0, exponent)
        + bytes(104)
    )


class CharacterMaterialProbeTests(unittest.TestCase):
    def test_decoy_count_empty_slots_and_unknown_values(self):
        blob = (
            struct.pack(">II", 2, 2)
            + record(b"first", [b"a", b"", b"c", b""], 4, 1000)
            + record(b"second", [b""] * 4, 0, 0)
        )
        first, second = find_table(blob, len(blob), 2)
        self.assertEqual(first["slots"], ["a", "", "c", ""])
        self.assertEqual(first["mode"], 4)
        self.assertEqual(first["values"][10], 1000)
        self.assertEqual(second["name"], "second")
        self.assertEqual(second["parameter_offset"], len(blob) - 148)

    def test_reject_incomplete_or_overlong_table(self):
        blob = struct.pack(">I", 1) + record(b"name", [b""] * 4, 0, 0)
        for data in (blob[:-1], blob + b"\0"):
            with self.assertRaises(ValueError):
                find_table(data, len(data), 1)

    def test_color_differences_are_reported_but_skin_changes_break_match(self):
        keys = ("position", "normal", "tangent", "bitangent", "uv", "joints", "weights")
        vertices = [dict.fromkeys(keys, (i % 3,)) for i in range(6)]
        for i, vertex in enumerate(vertices):
            vertex["color"] = int(i >= 3)
        geometry = {
            "vertices": vertices,
            "mesh_parts": [
                {"material_index": 0, "triangles": [(0, 1, 2)]},
                {"material_index": 1, "triangles": [(3, 4, 5)]},
            ],
        }
        self.assertEqual(coincident_parts(geometry)[0]["changed_colors"], 3)
        vertices[3]["joints"] = (23,)
        self.assertEqual(coincident_parts(geometry), [])
