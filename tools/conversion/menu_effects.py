"""Decode menu effect candidates from the paired PS3 VPC/VTG banks."""

import argparse
import struct
from pathlib import Path

from PIL import Image

SOURCE = Path("game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/vfx")
CANDIDATES = {1094: "reflections", 1008: "distortion", 1012: "dust", 143: "ripple"}


def texture_index(data):
    """Read the big-endian effect directory and its parallel texture lists."""
    if data[128:132] != b"ps3m":
        raise ValueError("Expected a PS3 VPC bank")
    sequences, table = (128 + struct.unpack_from(">I", data, offset)[0]
                        for offset in (0xA8, 0xB8))
    if data[sequences:sequences + 4] != b"psb " or data[table:table + 4] != b"ptp ":
        raise ValueError("Missing sequence or texture directory")
    count = struct.unpack_from(">H", data, table + 4)[0]
    if count != struct.unpack_from(">I", data, sequences + 4)[0]:
        raise ValueError("Mismatched effect counts")
    textures, effects = {}, {}
    for n in range(count):
        effect = struct.unpack_from(">H", data, sequences + 12 + 12 * n)[0]
        offset = table + struct.unpack_from(">I", data, table + 12 + 4 * n)[0]
        magic, entries, length = struct.unpack_from(">4sII", data, offset)
        if magic != b"ddp " or length != 12 + 12 * entries:
            raise ValueError(f"Invalid texture list for effect {effect}")
        references = []
        for j in range(entries):
            key, codec, width, height, position = struct.unpack_from(">4HI", data, offset + 12 + j * 12)
            references.append(key & 0x7FFF)
            if not key & 0x8000:
                textures[key] = (codec, width, height, position)
        effects[effect] = references
    return textures, effects


def decode(bank, record):
    codec, width, height, position = record
    if bank[128:132] != b"ps3v" or codec not in (0, 2):
        raise ValueError("Unsupported PS3 texture bank or format")
    start = 128 + struct.unpack_from(">I", bank, 0x90)[0] + position
    length = ((width + 3) // 4) * ((height + 3) // 4) * (8 if codec == 0 else 16)
    if start + length > len(bank):
        raise ValueError("Texture exceeds bank bounds")
    return Image.frombytes("RGBA", (width, height), bank[start:start + length],
                           "bcn", 1 if codec == 0 else 3)


def export(source, output):
    textures, effects = texture_index((source / "kb_common.vpc").read_bytes())
    bank = (source / "kb_common.vtg").read_bytes()
    output.mkdir(parents=True, exist_ok=True)
    for key, name in CANDIDATES.items():
        tile = decode(bank, textures[key])
        if name in ("reflections", "ripple"):
            tile = tile.getchannel("A")
        elif name == "distortion":
            tile = tile.convert("RGB")
        tile.save(output / f"{name}.png")
        print(name, key, tile.size, [n for n, ids in effects.items() if key in ids])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--out", type=Path, default=Path("output/menu_research/effects"))
    args = parser.parse_args()
    export(args.source, args.out)
