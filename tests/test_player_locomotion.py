import struct
import unittest

from research.player_locomotion_probe import parse_control, stamina


class PlayerLocomotionTest(unittest.TestCase):
    def test_control_group(self):
        data = struct.pack('>I', 0x100)
        data += bytes((0, 255, 16, 255))
        data += bytes((3,)) + bytes(11)
        data += bytes((2, 4, 10, 0)) + struct.pack('>HHhH', 20, 18, 20, 0)
        data += b'\xff' * 4
        self.assertEqual(parse_control(data), dict(
            flags=0x100, cancel_frame=16,
            arc=dict(takeoff_frame=4, landing_frame=10, gravity=2.1778,
                     horizontal_speed=18, vertical_speed=20)))

    def test_default_frames_are_omitted(self):
        control = parse_control(struct.pack('>I', 2) + b'\x00\xff\xff\xff' + b'\xff')
        self.assertEqual(control, dict(flags=2))

    def test_stamina_rows(self):
        database = bytearray(0xd0 + 31 * 0x68)
        for row in range(31):
            struct.pack_into('>I', database, 0xd0 + row * 0x68 + 0x50, 1000)
        self.assertEqual(stamina(database), [1000])


if __name__ == '__main__':
    unittest.main()
