"""Exercise the launcher without a display or original game files."""

import os
import struct
import tempfile
import time
import unittest
from importlib.util import find_spec
from pathlib import Path

from tools.launcher.catalog import DDS, GROUPS, PAK, XET

TOOLS = {tool.module: tool for group in GROUPS.values() for tool in group}


class CommandTests(unittest.TestCase):
    def test_pipeline_preserves_paths_and_order(self):
        with tempfile.TemporaryDirectory(prefix="my archives ") as source:
            self.assertEqual(TOOLS["pipeline"].commands([source, "raw files", "png files"]), [
                [PAK, source, "--out", "raw files", "--quiet"],
                [XET, "raw files", "--out", "png files", "--recursive"],
                [DDS, "raw files", "--out", "png files", "--recursive"],
            ])

    def test_missing_input_and_invalid_destination(self):
        with self.assertRaisesRegex(ValueError, "File or folder"):
            TOOLS[DDS].commands(["", "png", True])
        with self.assertRaisesRegex(ValueError, "PNG folder"):
            TOOLS[DDS].commands([__file__, __file__, True])

    def test_optional_values_flags_and_extra_arguments(self):
        self.assertEqual(TOOLS[PAK].commands([__file__, "raw", "", False], ["--workers", "2"]),
                         [[PAK, __file__, "--out", "raw", "--workers", "2"]])

    def test_multiple_names(self):
        tool = TOOLS["conversion.motion"]
        self.assertEqual(tool.commands(["chr1 chr2", ".", True]),
                         [[tool.module, "chr1", "chr2", "--kb-root", ".", "--curve-stats"]])


@unittest.skipUnless(find_spec("PySide6"), "requires requirements-ui.txt")
class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from tools.launcher.window import QApplication, Launcher
        cls.app = QApplication.instance() or QApplication([])
        from PySide6.QtCore import QSettings
        cls.settings_folder = tempfile.TemporaryDirectory()
        settings = QSettings(str(Path(cls.settings_folder.name) / "test.ini"), QSettings.IniFormat)
        cls.launcher = Launcher(settings)
        cls.window = cls.launcher.tools

    @classmethod
    def tearDownClass(cls):
        cls.launcher.close()
        cls.settings_folder.cleanup()

    def select(self, module, *values):
        from PySide6.QtWidgets import QLineEdit
        tree = self.window.tree
        for i, group in enumerate(GROUPS.values()):
            if TOOLS[module] in group:
                tree.setCurrentItem(tree.topLevelItem(i).child(group.index(TOOLS[module])))
                break
        edits = self.window.scroll.widget().findChildren(QLineEdit)
        for edit, value in zip(edits, values):
            edit.setText(str(value))

    def wait_for_finish(self):
        deadline = time.monotonic() + 15
        while not self.window.execute.isEnabled():
            self.app.processEvents()
            if time.monotonic() > deadline:
                self.window.cancel()
                self.fail("Launcher did not finish")
        return self.window.log.toPlainText()

    def test_failed_extraction_stops_pipeline(self):
        with tempfile.TemporaryDirectory() as source:
            self.select("pipeline", source, Path(source) / "raw", Path(source) / "png")
            self.window.execute.click()
            log = self.wait_for_finish()
            self.assertIn("no .pak file", log)
            self.assertNotIn(XET, log)
            self.assertTrue(self.window.status.text().startswith("Failed"))

    def test_cancel_stops_pipeline(self):
        with tempfile.TemporaryDirectory() as source:
            self.select("pipeline", source, Path(source) / "raw", Path(source) / "png")
            self.window.execute.click()
            self.window.stop.click()
            self.assertNotIn(XET, self.wait_for_finish())
            self.assertTrue(self.window.status.text().startswith("Stopped"))

    def test_dds_conversion(self):
        with tempfile.TemporaryDirectory(prefix="input folder ") as directory:
            source = Path(directory) / "image.dds"
            output = Path(directory) / "output folder"
            data = bytearray(136)
            data[:4] = b"DDS "
            struct.pack_into("<II", data, 12, 4, 4)
            data[84:88] = b"DXT1"
            source.write_bytes(data)
            self.select(DDS, source, output)
            self.window.execute.click()
            log = self.wait_for_finish()
            self.assertTrue((output / "image.png").is_file(), log)

    def test_map_vfx_modes(self):
        from PySide6.QtWidgets import QComboBox
        with tempfile.TemporaryDirectory(prefix="map vfx ") as folder:
            project = Path(folder)
            (project / "project.godot").touch()
            scene = project / "levels/castle_opening/castle_opening.tscn"
            scene.parent.mkdir(parents=True)
            scene.touch()
            self.select("conversion.map_vfx", "513", ".", "", folder, "", scene, "Map513")
            page = self.window.scroll.widget()
            mode = page.findChild(QComboBox)

            def command(index):
                mode.setCurrentIndex(index)
                return self.window.tool.commands([read() for read in self.window.readers])[0]

            extraction = command(0)
            self.assertEqual(extraction, ["conversion.map_vfx", "--map", "513", "--root", ".",
                                          "--out", "output/map513-vfx"])
            self.assertEqual(command(1), extraction + ["--project", folder, "--resources-only"])
            self.assertEqual(command(2), extraction + ["--project", folder, "--scene", "levels/castle_opening/castle_opening.tscn",
                                                       "--parent", "Map513"])
            scene.unlink()
            with self.assertRaisesRegex(ValueError, "tscn"):
                command(2)
            self.assertEqual(command(0), extraction)
