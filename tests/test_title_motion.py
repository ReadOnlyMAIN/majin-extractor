import unittest

from tools.conversion.title_menu import IDENTITY
from tools.conversion.title_motion import placements


class TitleMotionTest(unittest.TestCase):
    def test_move_hold_remove_and_reappear(self):
        frames = [
            (26, bytes.fromhex("06 0100 3300 00")), (1, b""),
            (26, bytes.fromhex("05 0100 1a28050000")), (1, b""),
            (1, b""), (28, bytes.fromhex("0100")), (1, b""),
            (70, bytes.fromhex("06 02 0100 3300 00 03")), (1, b""),
        ]
        ((depth, key), track), = placements(frames, 5)
        self.assertEqual((depth, key), (1, 51))
        self.assertEqual(track[0], (*IDENTITY, 1))
        self.assertEqual(track[1][4:6], (32, 128))
        self.assertEqual(track[2], track[1])
        self.assertEqual(track[3][-1], 0)
        self.assertEqual(track[4], track[0])

    def test_alpha_change_preserves_matrix(self):
        frames = [
            (26, bytes.fromhex("06 0100 3300 1a28050000")), (1, b""),
            (26, bytes.fromhex("09 0100 690040100200")), (1, b""),
        ]
        (_, track), = placements(frames, 2)
        self.assertEqual(track[0][:6], track[1][:6])
        self.assertEqual(track[1][-1], 0.5)
