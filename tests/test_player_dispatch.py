"""Verify direct selection patterns and the PS3 chr100 lookup paths."""
from pathlib import Path
import struct
import unittest

from research.player_dispatch_probe import immediate_calls, inspect


ELF = Path('output/research/motion-names/EBOOT.elf')
KB = Path('game_files/decompressed/KB')


class DispatchTests(unittest.TestCase):
    def test_immediate_argument_survives_store_but_not_clobber_or_branch(self):
        for middle, expected in [(0x901f1ac0, [285]), (0x80830000, []),
                                 (0x48000004, []), (0x38800003, [3])]:
            code = struct.pack('>III', 0x3880011d, middle, 0x48000009)
            self.assertEqual([i for i, _ in immediate_calls(code, 0x100, 0x110)], expected)
            self.assertFalse(list(immediate_calls(code, 0x100, 0x114)))

    @unittest.skipUnless(ELF.is_file() and (KB / 'motionSequence/chr100/chr100').is_file(),
                         'Local PS3 executable and chr100 resources required')
    def test_chr100_dispatch(self):
        report = inspect(ELF, KB)
        self.assertEqual(report['selected_count'], 361)
        self.assertEqual(report['outside_scanned_tables'], [379, 387, 388, 401, 431, 437])
        self.assertEqual([c['slots'] for c in report['chains']],
                         [[58, 59, 60], [53, 54, 55], [300, 301, 302], [429, 53, 54, 55], [433]])
        self.assertEqual(report['turns']['thresholds_degrees'], [45, 135])
        for row in report['turns']['selections']:
            expected = (90, -90, 180, -180)[(row['logical_id'] - 78) % 4]
            self.assertAlmostEqual(row['root_degrees'], expected, places=2)
        anon = {row['slot']: row for row in report['anonymous']}
        self.assertEqual(len(anon), 86)
        self.assertTrue(all(row['sequence_records'] == [None] * 4 for row in anon.values()))
        self.assertEqual(anon[294]['immediate_sites'][285][0]['branch'], '0x19989c')
        states = report['zero_span']
        self.assertEqual(len(states), 23)
        self.assertFalse(any(row['same_control_group'] for row in states))
        self.assertEqual(sum(row['control_flags'] != row['shared_curve_motion']['control_flags']
                             for row in states), 19)
        wall = next(row for row in states if row['name'] == 'c100_0010_run_wall_01_00')
        self.assertEqual((wall['slot'], wall['shared_curve_slot']), (292, 294))
        self.assertEqual((wall['control_flags'], anon[294]['control_flags']), ('0x0', '0x28'))
