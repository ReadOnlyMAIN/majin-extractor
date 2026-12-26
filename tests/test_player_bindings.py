"""Regression checks for PS3 player selection evidence."""
from pathlib import Path
import tempfile
import unittest

from research.player_binding_probe import inspect, scan_archives


ELF = Path('output/research/motion-names/EBOOT.elf')
KB = Path('game_files/decompressed/KB')


class PlayerBindingTests(unittest.TestCase):
    def test_literal_scan_distinguishes_camera_and_animation_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            name = 'c100_0100_run_03_00'
            for encoding in ('ascii', 'utf-16-le', 'utf-16-be'):
                data = ('camera0_c100_0\0' + name + '\0').encode(encoding)
                (root / (encoding + '.pak')).write_bytes(data)
            hits = scan_archives(root)['names']
            self.assertEqual([row['literals'] for row in hits], [[name]] * 3)

    @unittest.skipUnless(ELF.is_file() and (KB / 'motionSequence/chr100/chr100').is_file(),
                         'Local PS3 executable and chr100 resources required')
    def test_static_selection_is_not_a_name_mapping(self):
        report = inspect(ELF, KB)
        rows = report['unnamed_segments']
        self.assertEqual(len(rows), 86)
        self.assertEqual([r['source_slot'] for r in rows if not r['cells']], [401, 431])
        self.assertEqual(len(report['unresolved_states']), 23)
        self.assertTrue(all(not r['cells'] and r['storage_bytes'] == 0
                            for r in report['unresolved_states']))
        pairs = [(r['name'], c['slot'], c['matching_animated_groups'])
                 for r in rows for c in r['named_counterparts']]
        self.assertEqual(pairs, [('segment_040', 354, 32), ('segment_311', 350, 7),
                                 ('segment_312', 351, 6)])
