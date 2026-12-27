"""Convert the Latin glyphs of the PS3 Scaleform font library to a TrueType font.

The source is KB/flash/gfxfontlib_eur/gfxfontlib, extracted from
KB/flash/package/fspe_eur with pak_extractor.py. It holds one compacted font
(tag 1005) whose outlines are already quadratic, as TrueType expects.
"""

import argparse
import struct
import zlib
from pathlib import Path

if __package__:
    from .title_menu import Bits, tags
else:
    from title_menu import Bits, tags

FAMILY = "Majin Geometr231"
# Printable Latin ranges, general punctuation and the euro sign.
RANGES = ((0x20, 0x7E), (0xA0, 0x17F), (0x2013, 0x2026), (0x20AC, 0x20AC))
# (count, bit width) of the signed fields following each 4-bit edge type.
EDGES = {0: (1, 12), 1: (1, 20), 2: (1, 12), 3: (1, 20),
         4: (2, 6), 5: (2, 10), 6: (2, 14), 7: (2, 18),
         **{kind: (4, 5 + 2 * (kind - 8)) for kind in range(8, 16)}}


class CompactedFont:
    def __init__(self, body):
        # Offsets are relative to the font name, after the two-byte font id.
        self.data = body[2:]
        end = self.data.index(0)
        header = struct.unpack_from("<HHhhhII", self.data, end + 1)
        _, self.units, self.ascent, self.descent, _, count, size = header
        start = end + 1 + struct.calcsize("<HHhhhII")
        self.glyphs = {}
        for index in range(count):
            code, advance, offset = struct.unpack_from("<HhI", self.data, start + size + 8 * index)
            self.glyphs[code] = advance, offset

    def _signed(self, at):
        low = self.data[at]
        if not low & 1:
            return ((low >> 1) ^ 0x40) - 0x40, at + 1
        return (low >> 1) + (struct.unpack_from("b", self.data, at + 1)[0] << 7), at + 2

    def _count15(self, at):
        low = self.data[at]
        if not low & 1:
            return low >> 1, at + 1
        return (low >> 1) | (self.data[at + 1] << 7), at + 2

    def _count30(self, at):
        length = (self.data[at] & 3) + 1
        return int.from_bytes(self.data[at:at + length], "little") >> 2, at + length

    def contours(self, code):
        """Return TrueType style contours as lists of (x, y, on_curve), y down."""
        at = self.glyphs[code][1]
        for _ in range(4):
            _, at = self._signed(at)
        count, at = self._count15(at)
        result = []
        for _ in range(count):
            x, at = self._signed(at)
            y, at = self._signed(at)
            flag, at = self._count30(at)
            shared = flag & 1
            if shared:
                resume = at
                flag, at = self._count30(flag >> 1)
            points = [(x, y, True)]
            for _ in range(flag >> 1):
                kind = self.data[at] & 15
                number, bits = EDGES[kind]
                length = (4 + number * bits + 7) // 8
                word = int.from_bytes(self.data[at:at + length], "little") >> 4
                values = [(word >> (i * bits)) & ((1 << bits) - 1) for i in range(number)]
                values = [v - (1 << bits) if v >> (bits - 1) else v for v in values]
                at += length
                if kind < 2:
                    x += values[0]
                elif kind < 4:
                    y += values[0]
                elif kind < 8:
                    x, y = x + values[0], y + values[1]
                else:
                    cx, cy = x + values[0], y + values[1]
                    points.append((cx, cy, False))
                    x, y = cx + values[2], cy + values[3]
                points.append((x, y, True))
            if shared:
                at = resume
            if len(points) > 1 and points[-1] == points[0]:
                points.pop()
            result.append(points)
        return result


def read_font(path):
    movie = path.read_bytes()
    data = zlib.decompress(movie[8:])
    stage = Bits(data)
    stage.signed_group(4)
    for kind, body in tags(data, (stage.offset + 7) // 8 + 4):
        if kind == 1005:
            return CompactedFont(body)
    raise ValueError("No compacted font in the movie")


def glyph_record(contours):
    if not contours:
        return b"", (0, 0, 0, 0)
    points = [(x, -y, on) for contour in contours for x, y, on in contour]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    box = min(xs), min(ys), max(xs), max(ys)
    ends, total = [], 0
    for contour in contours:
        total += len(contour)
        ends.append(total - 1)
    record = struct.pack(f">hhhhh{len(ends)}HH", len(contours), *box, *ends, 0)
    record += bytes(1 if on else 0 for _, _, on in points)
    for axis in (0, 1):
        previous = 0
        for point in points:
            record += struct.pack(">h", point[axis] - previous)
            previous = point[axis]
    return record + bytes(-len(record) % 4), box


def character_map(codes):
    """Build a format 4 cmap with one segment per run of consecutive codes."""
    runs = []
    for glyph, code in enumerate(codes, 1):
        if runs and code == runs[-1][1] + 1:
            runs[-1][1] = code
        else:
            runs.append([code, code, glyph])
    runs.append([0xFFFF, 0xFFFF, 0])
    count = len(runs)
    power = 2 ** (count.bit_length() - 1)
    table = struct.pack(">HHHHHHH", 4, 16 + 8 * count, 0, 2 * count,
                        2 * power, power.bit_length() - 1, 2 * (count - power))
    table += struct.pack(f">{count}H", *(run[1] for run in runs)) + bytes(2)
    table += struct.pack(f">{count}H", *(run[0] for run in runs))
    table += struct.pack(f">{count}H", *((run[2] - run[0]) & 0xFFFF for run in runs))
    table += bytes(2 * count)
    return struct.pack(">HHHHI", 0, 1, 3, 1, 12) + table


def checksum(data):
    data += bytes(-len(data) % 4)
    return sum(struct.unpack(f">{len(data) // 4}I", data)) & 0xFFFFFFFF


def build(font):
    codes = [code for first, last in RANGES for code in range(first, last + 1)
             if code in font.glyphs]
    outlines = [[]] + [font.contours(code) for code in codes]
    advances = [font.units // 2] + [font.glyphs[code][0] for code in codes]
    records, boxes = zip(*(glyph_record(contours) for contours in outlines))
    offsets = [0]
    for record in records:
        offsets.append(offsets[-1] + len(record))
    count = len(records)
    inked = [box for record, box in zip(records, boxes) if record]
    box = (min(b[0] for b in inked), min(b[1] for b in inked),
           max(b[2] for b in inked), max(b[3] for b in inked))
    points = max(sum(map(len, contours)) for contours in outlines)

    names = {1: FAMILY, 2: "Regular", 3: FAMILY, 4: FAMILY, 6: FAMILY.replace(" ", "")}
    strings, entries = b"", b""
    for key, value in names.items():
        encoded = value.encode("utf-16-be")
        entries += struct.pack(">HHHHHH", 3, 1, 0x409, key, len(encoded), len(strings))
        strings += encoded

    tables = {
        b"OS/2": struct.pack(">HhHHH11h10s4I4sHHHhhhHH", 0, sum(advances) // count, 400, 5, 0,
                             0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, bytes(10), 1, 0, 0, 0, b"MAJN",
                             0x40, codes[0], codes[-1], font.ascent, -font.descent, 0,
                             font.ascent, font.descent),
        b"cmap": character_map(codes),
        b"glyf": b"".join(records),
        b"head": struct.pack(">IIIIHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 0x000B,
                             font.units, 0, 0, *box, 0, 8, 2, 1, 0),
        b"hhea": struct.pack(">IhhhHhhhhhh10xH", 0x10000, font.ascent, -font.descent, 0,
                             max(advances), box[0], 0, box[2], 1, 0, 0, count),
        b"hmtx": b"".join(struct.pack(">Hh", advance, glyph_box[0])
                          for advance, glyph_box in zip(advances, boxes)),
        b"loca": struct.pack(f">{count + 1}I", *offsets),
        b"maxp": struct.pack(">IHHHHHHHHHHHHHH", 0x10000, count, points,
                             max(map(len, outlines)), 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": struct.pack(">HHH", 0, len(names), 6 + 12 * len(names)) + entries + strings,
        b"post": struct.pack(">IIhhIIIII", 0x30000, 0, 0, 0, 0, 0, 0, 0, 0),
    }
    power = 2 ** (len(tables).bit_length() - 1)
    header = struct.pack(">IHHHH", 0x10000, len(tables), 16 * power,
                         power.bit_length() - 1, 16 * (len(tables) - power))
    offset = len(header) + 16 * len(tables)
    directory, payload = b"", b""
    for tag, table in sorted(tables.items()):
        directory += struct.pack(">4sIII", tag, checksum(table), offset + len(payload), len(table))
        payload += table + bytes(-len(table) % 4)
    result = bytearray(header + directory + payload)
    head = result.index(b"\x5f\x0f\x3c\xf5") - 12
    result[head + 8:head + 12] = struct.pack(">I", (0xB1B0AFBA - checksum(bytes(result))) & 0xFFFFFFFF)
    return bytes(result), len(codes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="extracted gfxfontlib movie")
    parser.add_argument("output", type=Path, help="TrueType file to write")
    args = parser.parse_args()
    ttf, glyph_count = build(read_font(args.source))
    args.output.write_bytes(ttf)
    print(f"{args.output}: {glyph_count} glyphs, {len(ttf)} bytes")
