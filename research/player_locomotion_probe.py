"""Export the PS3 player's locomotion timing, ballistics and stamina data."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

from research.player_dispatch_probe import BUILD
from tools.conversion.motion.package import parse_motion_package
from tools.research.tar_cpu_inspect import ElfMemory


FPS = 30
# 0x2d25dc multiplies the stored gravity by this value (980.665 / 30^2 / 10).
GRAVITY_SCALE = 0.1088889
# Weapon sheathed: 0x2b6cd8 selects the first table shifted by 98 entries.
FIRST_TABLE = 0xeab060
SECOND_TABLE = 0xeab120
RECORD_SIZES = {0: 4, 1: 8, 2: 12, 3: 12}
LOCOMOTION = (
    *range(1, 25), 50, 51, 58, *range(71, 86), 95, 96, 120, 134, 135, 136,
    206, 234, 294, 305, 402, 416,
)
CONSTANTS = {
    'turn_rate': (0x3f4ccccd, 'fraction of the heading error removed per frame'),
    'fall_gravity': (0x400b78ec, 'cm per frame squared'),
    'injury_drop': (0x44960000, 'cm'),
    'heavy_landing_drop': (0x442f0000, 'cm'),
    'blend_frames': (0x40800000, 'frames'),
}


def parse_control(data, offset=0):
    """Decode one control group as read by 0x2d25dc."""
    flags, = struct.unpack_from('>I', data, offset)
    offset += 4
    control = dict(flags=flags)
    while data[offset] < 4:
        tag = data[offset]
        if tag == 0:
            # 255 leaves the default, which is the last frame.
            for name, value in zip(('command_frame', 'cancel_frame'), data[offset + 1:offset + 3]):
                if value != 255:
                    control[name] = value
        elif tag == 2:
            gravity, speed, lift = struct.unpack_from('>HHh', data, offset + 4)
            control['arc'] = dict(takeoff_frame=data[offset + 1], landing_frame=data[offset + 2],
                                  gravity=round(gravity * GRAVITY_SCALE, 4),
                                  horizontal_speed=speed, vertical_speed=lift)
        offset += RECORD_SIZES[tag]
    return control


def stamina(database):
    """Return the distinct maxima of the 31 hero level rows (+0x50)."""
    return sorted({struct.unpack_from('>I', database, 0xd0 + row * 0x68 + 0x50)[0]
                   for row in range(31)})


def inspect(elf, root):
    image = elf.read_bytes()
    if hashlib.sha256(image).hexdigest() != BUILD:
        raise ValueError('Unsupported PS3 executable')
    memory = ElfMemory(image)
    path = root / 'motionPackage/chr100/BigEndian/chr100'
    package = parse_motion_package(path)
    data = path.read_bytes()
    motions = {}
    for logical_id in LOCOMOTION:
        address = (FIRST_TABLE + 2 * (logical_id - 1) if logical_id < 99
                   else SECOND_TABLE + 2 * (logical_id - 100))
        number, = struct.unpack('>H', memory.read(address, 2))
        slot = number - 2
        control = parse_control(
            data, package.slots[-2].start + package.curve_index.entry_offsets[slot])
        motions[logical_id] = dict(slot=slot, **control)
    database = (root / 'data/data_base/ParamCharaData').read_bytes()
    return dict(executable_sha256=BUILD, fps=FPS, distance_unit='cm', motions=motions,
                stamina_maximum=stamina(database),
                constants={name: dict(value=round(struct.unpack('>f', word.to_bytes(4, 'big'))[0], 4),
                                      unit=unit)
                           for name, (word, unit) in CONSTANTS.items()})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--kb-root', type=Path, default=Path('game_files/decompressed/KB'))
    parser.add_argument('--json', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.elf, args.kb_root)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
