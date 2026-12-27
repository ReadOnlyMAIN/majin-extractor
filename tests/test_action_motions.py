import struct
import unittest

from research.action_motion_probe import parse_action_table, parse_links
from research.qstm_track_probe import parse_tracks


def qstm_block(events=(0x80000003, 5, 9), size=None):
    header = struct.pack('>4I', 0x7173746d, 2, 7, 1).ljust(0x80, b'\0')
    by_type = bytearray(b'\xff' * 32)
    by_type[2 ^ 3] = 0
    body = struct.pack('>2I', 40, 1) + by_type + struct.pack('>I', 0x2c)
    body += struct.pack('>I', 0x30)  # track offset table
    data = struct.pack(f'>{len(events)}I', *events)
    body += struct.pack('>6I', 2, 0, 0, 0x808, len(data) if size is None else size, 0) + data
    return header + body


class QstmTrackTest(unittest.TestCase):
    def test_frames_and_ranges(self):
        state = parse_tracks(qstm_block())
        self.assertEqual(state['last_frame'], 40)
        self.assertEqual(state['tracks'], [dict(type=2, flags=[0, 0x808], events=[[3], [5, 9]])])

    def test_unexplained_bytes_are_rejected(self):
        with self.assertRaises(ValueError):
            parse_tracks(qstm_block() + b'\0\0\0\x01')


class ActionTableTest(unittest.TestCase):
    def test_play_motion_commands_follow_their_action(self):
        words = [0x00544341, 0, 0, 0, 2, 0, 0, 0]
        first = 10 * 4
        words += [first, first + 24]
        words += [0x200a, 10, 44, 0, 4, 0x3f800000]
        words += [0x200a, 10, 96, 0, 4, 0x3f800000]
        data = struct.pack(f'>{len(words)}I', *words)
        self.assertEqual(parse_action_table(data), [(0, 44), (1, 96)])

    def test_character_links(self):
        record = [72, 0, 0, 0, 0, 3, 4, 64, 5, 0, 2013, 0, 1, 0, 0, 0, 0]
        words = [0x4448434c] + [0] * 15 + record
        data = struct.pack(f'>{len(words)}I', *words)
        pairs = parse_links(data, ['KB/motionPackage/', 'chr301/ENDIAN/chr301'])
        self.assertEqual(dict(pairs), {(3, 'chr301'): 1, (4, 'chr301'): 1, (5, 'chr301'): 1})


if __name__ == '__main__':
    unittest.main()
