"""Bake the PS3 pause menu artwork from its Scaleform movies and DDS textures.

The movies come from menufgfx.pak and optionfgfx.pak. Extract both with
pak_extractor.py into one folder, then point --movies at its KB/flash.
Placements follow the movies on their 1280 x 720 stage.
"""

import argparse
import re
import zlib
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

if __package__:
    from .title_menu import IDENTITY, Bits, compose, tags, uint16
else:
    from title_menu import IDENTITY, Bits, compose, tags, uint16

TEXTURES = Path("game_files/decompressed/KB/flash")
STAGE = (1280, 720)
BITMAP = 1001
SPRITE = 39
SHAPES = (2, 22, 32, 83)


def move(x, y, mirrored=False, flipped=False):
    return (-1 if mirrored else 1, 0, 0, -1 if flipped else 1, x, y)


class Movie:
    def __init__(self, movies, textures, folder, name):
        movie = (movies / folder / name).read_bytes()
        if movie[:3] != b"CFX":
            raise ValueError(f"{name} is not a Scaleform movie")
        data = zlib.decompress(movie[8:])
        stage = Bits(data)
        stage.signed_group(4)
        records = tags(data, (stage.offset + 7) // 8 + 4)
        self.definitions = {uint16(body): (kind, body) for kind, body in records
                            if kind in (*SHAPES, SPRITE, BITMAP)}
        self.textures, self.name = textures / folder, name

    def bitmap(self, key):
        _, body = self.definitions[key]
        with Image.open(self.textures / f"{self.name}_I{key:X}") as image:
            return image.convert("RGBA").resize((uint16(body[4:]), uint16(body[6:])))

    def draw(self, canvas, key, transform=IDENTITY, origin=(0, 0)):
        """Paint the first frame of a shape or sprite, offset by the canvas origin."""
        kind, body = self.definitions[key]
        if kind == SPRITE:
            for child, matrix in self.first_frame(body):
                self.draw(canvas, child, compose(transform, matrix), origin)
        elif kind in SHAPES:
            # Menu shapes are rectangles with clipped bitmap fills.
            for fill in re.finditer(rb"[\x40-\x43](.)\x00", body, re.DOTALL):
                bitmap = fill[1][0]
                if self.definitions.get(bitmap, (0,))[0] != BITMAP:
                    continue
                e, f, g, h, u, v = Bits(body[fill.end():]).matrix()
                a, b, c, d, x, y = compose(transform, (e / 20, f / 20, g / 20, h / 20, u, v))
                x, y = x - origin[0], y - origin[1]
                det = a * d - b * c
                inverse = (d / det, -c / det, (c * y - d * x) / det,
                           -b / det, a / det, (b * x - a * y) / det)
                canvas.alpha_composite(self.bitmap(bitmap).transform(
                    canvas.size, Image.Transform.AFFINE, inverse, Image.Resampling.BILINEAR))

    @staticmethod
    def first_frame(body):
        children = {}
        for kind, record in tags(body, 4):
            if kind == 1:
                break
            if kind not in (26, 70) or not record[0] & 2:
                continue
            index = 4 if kind == 70 else 3
            matrix = Bits(record[index + 2:]).matrix() if record[0] & 4 else IDENTITY
            children[uint16(record[index - 2:])] = uint16(record[index:]), matrix
        return [children[depth] for depth in sorted(children)]


def layer(size, origin, *parts):
    canvas = Image.new("RGBA", size)
    for movie, key, transform in parts:
        movie.draw(canvas, key, transform, origin)
    return canvas


def tint(image, red, green, blue):
    channels = image.split()
    scaled = [channel.point(lambda value, gain=gain: min(255, round(value * gain)))
              for channel, gain in zip(channels, (red, green, blue))]
    return Image.merge("RGBA", (*scaled, channels[3]))


def bake(movies, textures, output):
    menu = Movie(movies, textures, "menu", "menu_menu")
    option = Movie(movies, textures, "option", "option_option")
    pad = Movie(movies, textures, "option", "option_help_Ps3")
    output.mkdir(parents=True, exist_ok=True)

    # Both side ornaments with their dark panels, as settled on the Options tab.
    frame = Image.new("RGBA", STAGE)
    for side, x, y in [(False, 78, 324), (True, 1202, 371)]:
        for key, place in [(0x15, (-4, 256)), (0x19, (0, -104)), (0x1F, (0, 104)), (0x1D, (0, 0))]:
            # Ornaments are mirrored inside the stick sprite, the panel is not.
            local = move(*place, mirrored=key != 0x15, flipped=key == 0x1F)
            menu.draw(frame, key, compose(move(x, y, mirrored=side), local))
    frame.crop((0, 100, 1280, 600)).save(output / "frame.png")

    # Tab banner of the first zone: the hero and Majin medallions stay empty
    # (sprites 0x30 and 0x2A add their icons later in the game) and Options is lit.
    banner = layer((384, 176), (448, 0),
                   (menu, 0x12, move(640, 110.95)), (menu, 0x0A, move(640, 125)),
                   (menu, 0x0E, move(640, 138)))
    lit = layer((384, 176), (448, 0), (menu, 0x26, move(744, 79)))
    banner.alpha_composite(tint(lit, 0.45, 0.8, 1.35))
    banner.save(output / "header.png")

    glyphs = textures / "option"
    for name, glyph in [("ring_l", 0x3C), ("ring_r", 0x45)]:
        ring = layer((128, 128), (-64, -56), (menu, 0x02, IDENTITY), (menu, 0x05, move(0, 32)))
        with Image.open(glyphs / f"option_help_Ps3_I{glyph:X}") as image:
            # The 64 px glyph is shown at half size, centred on the ring.
            ring.alpha_composite(image.convert("RGBA").resize((32, 32)), (48, 40))
        ring.save(output / f"{name}.png")

    # Thin lines around the separate "Return to Title Screen" entry.
    subbar = layer((640, 58), (-320, -29), (option, 0x24, IDENTITY))
    # Filtering leaves a faint seam where the mirrored halves meet.
    subbar.paste(subbar.crop((317, 0, 318, 58)).resize((4, 58)), (318, 0))
    subbar.save(output / "subbar.png")
    # Divider above the controller screen title.
    layer((330, 96), (96, 0), (option, 0x2F, IDENTITY)).save(output / "divider.png")

    # Controller screen: the DualShock and every button glyph, without the text.
    root = move(643.8, 360)
    diagram = Image.new("RGBA", (1280, 414))
    for key, place in [
            (0x1D, (0, 0)), (0x0C, (183, 167)), (0x09, (182.5, 12)), (0x06, (182.5, 48)),
            (0x03, (182.5, 119)), (0x3B, (26, -147)), (0x3E, (-139, -140)), (0x41, (-222, 120)),
            (0x44, (-222, 78)), (0x47, (161, -89)), (0x03, (234, 167)), (0x0C, (183, 83)),
            (0x3B, (216, -32)), (0x23, (-27, -147)), (0x4A, (-222, 165))]:
        scale = (0.875, 0, 0, 0.875) if key <= 0x0C else (1, 0, 0, 1)
        pad.draw(diagram, key, compose(root, (*scale, *place)), (0, 140))
    for key, place in [(0x24, (-147.3, -57.9))]:
        pad.draw(diagram, key, compose(root, move(*place)), (0, 140))
    diagram.save(output / "diagram.png")

    # The movie brightens this cloth texture at runtime. Colors follow the PS3 capture.
    with Image.open(glyphs / "option_help_Ps3_IE") as image:
        cloth = image.convert("L").resize((1280, 414))
    half = Image.new("L", (640, 1))
    half.putdata([min(255, round(255 * (x / 639) ** 0.8)) for x in range(640)])
    glow = Image.new("L", (1280, 1))
    glow.paste(half, (0, 0))
    glow.paste(half.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (640, 0))
    panel = Image.composite(Image.new("RGB", (1280, 414), (13, 97, 78)),
                            Image.new("RGB", (1280, 414), (14, 44, 41)), glow.resize((1280, 414)))
    mean = ImageStat.Stat(cloth).mean[0]
    grain = cloth.point(lambda value: round(max(0, min(255, 128 + (value - mean) * 0.6))))
    panel = ImageChops.add(panel, Image.merge("RGB", (grain,) * 3), 1, -128)
    panel.paste((92, 112, 78), (0, 0, 1280, 2))
    panel.paste((92, 112, 78), (0, 412, 1280, 414))
    panel = panel.convert("RGBA")
    panel.putalpha(240)
    panel.save(output / "panel.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--movies", type=Path, required=True, help="extracted KB/flash movies")
    parser.add_argument("--textures", type=Path, default=TEXTURES)
    parser.add_argument("--out", type=Path, default=Path("output/menu_research/pause"))
    args = parser.parse_args()
    bake(args.movies, args.textures, args.out)
