"""Reassemble the split Scaleform UI textures at their CFX placement coordinates."""

import argparse
from pathlib import Path

from PIL import Image, ImageOps

SOURCE = Path("game_files/decompressed/KB/flash")
OUTPUT = Path("output/menu_research/interface")


def tile(name, index):
    with Image.open(SOURCE / f"{name}_I{index:X}") as image:
        return image.convert("RGBA")


def bake(output=OUTPUT):
    output.mkdir(parents=True, exist_ok=True)
    data = (SOURCE / "texture/texture_bg").read_bytes()
    if data[128:132] != bytes.fromhex("050002d0") or len(data) != 460936:
        raise ValueError("Expected 1280x720 BC1 background")
    Image.frombytes("RGBA", (1280, 720), data[136:], "bcn", 1).convert("RGB").save(output / "water.png")

    def option(index):
        return tile("option/option_option", index)

    def menu(index):
        return tile("menu/menu_menu", index)

    def save(index):
        return tile("saveload/saveload_saveload", index)

    def assemble(name, size, layers):
        canvas = Image.new("RGBA", size)
        for part, x, y, mirrored in layers:
            canvas.alpha_composite(part, (x, y))
            if mirrored:
                canvas.alpha_composite(ImageOps.mirror(part), (size[0] - x - part.width, y))
        canvas.save(output / f"{name}.png")

    # Both states share an origin at (521, 48). The one-pixel strips are fills.
    assemble("row", (513, 96), [
        (option(2), 0, 15, True), (option(3), 0, 23, True),
        (option(1), 256, 23, False)])
    assemble("light", (513, 96), [
        (option(0x17), 0, 0, True), (option(0x16), 0, 64, True),
        (option(0x15), 256, 14, False)])
    # I21 has transparent padding on the right. Mirror its left half at the midpoint.
    assemble("ornament", (398, 32), [
        (save(0x22), 0, 0, True), (save(0x21).crop((0, 0, 43, 32)), 156, 0, True),
        (save(0x20), 126, 0, True)])
    assemble("side", (64, 424), [
        (menu(0x18), 0, 0, False), (menu(0x17), 0, 128, False),
        (menu(0x1C), 21, 192, False), (menu(0x1B), 21, 224, False),
        (ImageOps.flip(menu(0x17)), 0, 232, False),
        (ImageOps.flip(menu(0x18)), 0, 296, False)])
    assemble("footer", (1078, 212), [
        (save(2).resize((260, 211)), 0, 0, True),
        (save(1).resize((279, 211)), 260, 0, True),
        (save(4), 21, 5, True), (save(5).resize((524, 32)), 277, 7, False)])
    assemble("gauge", (129, 32), [
        (option(0x12).resize((1, 32)), 64, 0, False), (option(0x11), 0, 0, True)])
    option(0xD).save(output / "arrow.png")
    for name, index in [("accept", 1), ("cancel", 4), ("extra", 7), ("pad", 0x1C)]:
        tile("option/option_help_Ps3", index).save(output / f"{name}.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUTPUT)
    bake(parser.parse_args().out)
