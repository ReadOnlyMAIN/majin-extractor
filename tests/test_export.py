"""Exercise the guided export on a tiny synthetic game dump."""

import struct
import tempfile
import unittest
import zlib
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path

from tools.export import __main__ as cli
from tools.export.audio import streams
from tools.export.game import find_kb, pak_index, scan
from tools.export.targets import discover


def pak(*resources):
    """Build an archive holding (name, payload) resources, one deflate block each."""
    table = bytearray()
    body = bytearray()
    for name, payload in resources:
        compressor = zlib.compressobj(wbits=-15)
        packed = compressor.compress(payload) + compressor.flush()
        block = struct.pack(">II", 1, len(packed)).ljust(128, b"\0") + packed
        record = bytearray(0x120)
        struct.pack_into(">II", record, 0, len(payload), 1)
        record[16:16 + len(name)] = name.encode()
        struct.pack_into(">4I", record, 272, len(block), len(payload), 1, 0)
        table += record
        body += block
    header = bytearray(0x88)
    header[:4] = b"\0kap"
    struct.pack_into(">II", header, 0x80, len(table), len(resources))
    return bytes(header + table + body)


def export(*args):
    with redirect_stdout(StringIO()):
        return cli.main([str(arg) for arg in args])


class DumpTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="game dump ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.kb = self.root / "PS3_GAME/USRDIR/finalizedPS3/KB"
        package = self.kb / "package"
        package.mkdir(parents=True)
        nested = pak(("KB/flash/menu", b"menu graphics, long enough"))
        for name, resources in {
            "static": [("KB/data/world", b"world data, long enough")],
            "chr100": [("KB/chara/chr100/notes", b"player, long enough")],
            "chr721": [("KB/chara/chr721/notes", b"accessory, long enough")],
            "map101_0": [("KB/map/map101/notes", b"level part 0, long enough")],
            "map101_1": [("KB/map/map101/events", b"level part 1, long enough")],
            "fr": [("KB/flash/package/fgfx", nested)],
        }.items():
            (package / f"{name}.pak").write_bytes(pak(*resources))

    def test_game_folder_and_catalog(self):
        self.assertEqual(find_kb(self.root), self.kb)
        self.assertEqual(find_kb(self.kb / "package"), self.kb)
        self.assertIsNone(find_kb(Path(tempfile.gettempdir()) / "no game here"))
        catalog = {item.id: item for item in scan(self.kb)}
        self.assertEqual([path.stem for path in catalog["chr1"].paks], ["chr100", "chr721"])
        self.assertEqual([path.stem for path in catalog["map101"].paks], ["map101_0", "map101_1"])
        self.assertEqual(catalog["text-fr"].category, "interface")
        self.assertEqual(pak_index(catalog["static"].paks[0])[0][0], "KB/data/world")

    def test_original_export_unpacks_only_the_selection(self):
        out = self.root / "out folder"
        code = export("--game", self.root, "--target", "original", "--out", out, "map101", "text-fr")
        self.assertEqual(code, 0)
        self.assertEqual(
            sorted(path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()),
            ["KB/flash/menu", "KB/map/map101/events", "KB/map/map101/notes"])

    def test_open_export_cleans_its_work_folder(self):
        out = self.root / "assets"
        code = export("--game", self.root, "--out", out, "text-fr")
        self.assertEqual(code, 0)
        self.assertTrue((out / "flash/menu").is_file())
        self.assertEqual(list(out.glob(cli.WORK_PREFIX + "*")), [])

    def test_targets_and_godot_destination(self):
        targets = discover()
        self.assertEqual(list(targets), ["original", "open", "godot"])
        self.assertIn("empty folder", targets["godot"].check(self.kb))
        self.assertEqual(targets["godot"].check(self.root / "new project"), "")

    def test_audio_streams_skip_truncated_headers(self):
        stream = struct.pack(">4s4I", b"MSFC", 3, 1, 4, 22050).ljust(64, b"\0") + b"data"
        data = b"bank" + stream + b"MSFC" + bytes(80)
        self.assertEqual(list(streams(data)), [(4, 4 + len(stream))])


if __name__ == "__main__":
    unittest.main()
