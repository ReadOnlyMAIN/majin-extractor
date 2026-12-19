"""Bake the PS3 title_menu_dark_blur first pose from Scaleform and external DDS files."""

import argparse
import re
import zlib
from pathlib import Path

from PIL import Image, ImageChops

MOVIE = "title_menu_dark_blur"
IDENTITY = (1, 0, 0, 1, 0, 0)


def uint16(data):
    return int.from_bytes(data[:2], "little")


def tags(data, offset):
    while offset < len(data):
        header = uint16(data[offset:])
        if header == 0:
            break
        offset += 2
        size = header & 63
        if size == 63:
            size = int.from_bytes(data[offset:offset + 4], "little")
            offset += 4
        if offset + size > len(data):
            raise ValueError("Truncated movie tag")
        yield header >> 6, data[offset:offset + size]
        offset += size


class Bits:
    def __init__(self, data):
        self.data = data
        self.offset = 0

    def read(self, count=1):
        value = 0
        for _ in range(count):
            byte, bit = divmod(self.offset, 8)
            value = (value << 1) | ((self.data[byte] >> (7 - bit)) & 1)
            self.offset += 1
        return value

    def signed_group(self, count=2):
        width = self.read(5)
        sign = (1 << width) // 2
        return [(self.read(width) ^ sign) - sign for _ in range(count)]

    def matrix(self):
        a, d = self.signed_group() if self.read() else (65536, 65536)
        b, c = self.signed_group() if self.read() else (0, 0)
        x, y = self.signed_group()
        return a / 65536, b / 65536, c / 65536, d / 65536, x / 20, y / 20


def compose(parent, child):
    a, b, c, d, x, y = parent
    e, f, g, h, u, v = child
    return (a*e + c*f, b*e + d*f, a*g + c*h, b*g + d*h,
            x + a*u + c*v, y + b*u + d*v)


def first_pose(records, parent=IDENTITY):
    for kind, body in records:
        if kind == 1:
            break
        if kind in (26, 70) and body[0] & 2:
            index = 4 if kind == 70 else 3
            matrix = Bits(body[index + 2:]).matrix() if body[0] & 4 else IDENTITY
            yield uint16(body[index:]), compose(parent, matrix)


def render(source, output):
    movie = (source / MOVIE).read_bytes()
    data = zlib.decompress(movie[8:])
    stage = Bits(data)
    if movie[:4] != b"CFX\x09" or stage.signed_group(4) != [0, 25600, 0, 14400]:
        raise ValueError("Unsupported title movie")
    records = list(tags(data, (stage.offset + 7) // 8 + 4))
    definitions = {uint16(body): (kind, body) for kind, body in records
                   if kind in (2, 22, 32, 83, 39, 1001)}

    def texture(key):
        _, body = definitions[key]
        path = source / f"{MOVIE}_I{key:X}"
        with Image.open(path) as image:
            return image.convert("RGBA").resize((uint16(body[4:]), uint16(body[6:])))

    canvas = Image.new("RGB", (1280, 720))
    def draw(key, transform, light=0):
        kind, body = definitions[key]
        if kind == 39:
            for child, matrix in first_pose(tags(body, 4), transform):
                draw(child, matrix, light)
            return
        # The title uses clipped rectangular bitmap fills. Ignore duplicate
        # tween endpoints and vector masks, which need a full Flash renderer.
        seen = set()
        for match in re.finditer(rb"[AC](.)\x00", body, re.DOTALL):
            bitmap = match[1][0]
            if bitmap in seen or bitmap == 126 or definitions.get(bitmap, (0,))[0] != 1001:
                continue
            seen.add(bitmap)
            tile = texture(bitmap).convert("RGB")
            if bitmap == 188:
                # Feather the fog strip where Flash mirrors the texture.
                fade = Image.new("L", (tile.width, 1))
                fade.putdata([min(255, 4 * min(i, tile.width - 1 - i)) for i in range(tile.width)])
                tile = ImageChops.multiply(tile, fade.resize(tile.size).convert("RGB"))
            e, f, g, h, u, v = Bits(body[match.end():]).matrix()
            a, b, c, d, x, y = compose(transform, (e/20, f/20, g/20, h/20, u, v))
            det = a*d - b*c
            inverse = (d/det, -c/det, (c*y-d*x)/det, -b/det, a/det, (b*x-a*y)/det)
            layer = tile.transform(canvas.size, Image.Transform.AFFINE, inverse,
                                   Image.Resampling.BICUBIC, fillcolor="black" if light else "white")
            if light:
                strength = light
                layer = Image.blend(canvas, ImageChops.add(canvas, layer), strength)
            else:
                layer = ImageChops.multiply(canvas, layer)
            canvas.paste(layer)

    for key, transform in first_pose(records):
        if key == 49:
            canvas.paste("white", (0, 0, 1280, 720))
        if 49 <= key <= 190:
            draw(key, transform, {187: .07, 190: .28}.get(key, .65 if key >= 182 else 0))
    output.mkdir(parents=True, exist_ok=True)
    canvas.crop((0, 80, 1277, 636)).save(output / "forest.png")
    texture(0x1E).save(output / "logo.png")
    texture(4).save(output / "copyright.png")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    render(args.source, args.output)
