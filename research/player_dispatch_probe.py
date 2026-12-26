"""Audit PS3 chr100 selection, sequence playback and per-motion controls."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import struct

from research.player_binding_probe import inspect as bindings
from tools.conversion.motion.curves import decode_curve_block
from tools.conversion.motion.layout import decode_transform_layout
from tools.conversion.motion.transforms import euler_quaternion, quat_rotate, sample_scalar
from tools.conversion.motion.package import parse_motion_package
from tools.conversion.motion.sequence import parse_sequence_index
from tools.research.tar_cpu_inspect import ElfMemory


# Addresses and instruction semantics in PLAYER_MOTION_SELECTION_FINDINGS.md
# are build-specific. Pin the entire image, including TOC and jump tables.
BUILD = '4545d083e43159c7d08e83a60e5b342993de79547da5a602aabb18ba809c1f80'


def immediate_calls(code, start, target):
    """Find straight-line li r4,ID ... b[l] target patterns, not runtime hits."""
    pending = None
    for i, (word,) in enumerate(struct.iter_unpack('>I', code)):
        pc = start + i * 4
        op = word >> 26
        rt = (word >> 21) & 31
        if word >> 16 == 0x3880:  # addi r4,r0,imm (li)
            pending = (pc, word & 0xffff)
        elif pending and pc - pending[0] <= 24:
            if abs(target - pc) < 0x2000000 and word & 0xfffffffe == (0x48000000 | ((target - pc) & 0x3fffffc)):
                yield pending[1], dict(load=hex(pending[0]), branch=hex(pc))
            # Only pass non-updating stores, compares, unrelated loads/adds,
            # and register moves (or rA,rS,rB) that leave r4 intact.
            if op in (10, 11, 36, 38, 44, 52, 54) or (
                op in (14, 15, 32, 34, 40, 42) and rt != 4
            ) or (op == 31 and (word >> 1) & 1023 == 444 and (word >> 16) & 31 != 4):
                continue
            pending = None


def chains(memory, toc):
    """Action 13, character pair index 0, list selectors 1..5."""
    jump = memory.word(toc - 5856)
    if jump + memory.word(jump + 13 * 4) != 0x2d3ba0:
        raise ValueError('Unexpected action 13 dispatch')
    base = memory.word(toc - 6724)
    for selector in range(1, 6):
        pointer = memory.word(base + (selector - 1) * 4)
        numbers = []
        for i in range(5):
            number, = struct.unpack('>H', memory.read(pointer + i * 2, 2))
            if not number:
                break
            numbers.append(number)
        else:
            raise ValueError('Unterminated motion list')
        yield dict(selector=selector, address=hex(pointer), engine_numbers=numbers)


def heading_change(package, block):
    """Unwrap the heading of the root's rotated +Z axis at source frames."""
    layout = decode_transform_layout(decode_curve_block(block), package.skeleton.bone_count)
    root = next(g for g in layout.groups if g.joint == 0 and g.path == 'rotation')
    angles = []
    for frame in range(int.from_bytes(block.header[2:], 'big')):
        q = euler_quaternion([sample_scalar(t, frame) for t in root.tracks])
        x, _, z = quat_rotate(q, (0, 0, 1))
        angles.append(math.atan2(x, z))
    return math.degrees(sum(math.remainder(b - a, math.tau) for a, b in zip(angles, angles[1:])))


def turn_dispatch(memory, package, toc):
    """Read both angle branches and both player table modes."""
    blocks = {b.slot_index - 1: b for b in package.curve_blocks}
    first = memory.word(toc - 6596)
    turns = []
    for pc in (0x2e5154, 0x2e50b4, 0x2e51b4, 0x2e4ec0,
               0x2e511c, 0x2e50f0, 0x2e520c, 0x2e4d28):
        word = memory.word(pc)
        if word >> 16 != 0x3940:
            raise ValueError('Expected li r10 at turn dispatch')
        logical_id = word & 0xffff
        for shift in (0, 196):
            address = first + shift + 2 * (logical_id - 1)
            slot = int.from_bytes(memory.read(address, 2), 'big') - 2
            turns.append(dict(pc=hex(pc), logical_id=logical_id, shift=shift, slot=slot,
                              root_degrees=heading_change(package, blocks[slot])))
    return dict(thresholds_degrees=[memory.toc_float(pc, toc) for pc in (0x2e4ea0, 0x2e4e80)],
                selections=turns)


def inspect(elf, root):
    source = bindings(elf, root)
    if source['executable_sha256'] != BUILD:
        raise ValueError('Unsupported PS3 executable')
    memory = ElfMemory(elf.read_bytes())
    package = parse_motion_package(Path(source['source_package']))
    groups = package.curve_index.groups
    tables = parse_sequence_index(Path(source['source_sequence'])).tables
    if tables[4]:
        raise ValueError('Unexpected fifth sequence table')
    records = {row['record']: row['name'] for key in ('named_bindings', 'unresolved_states')
               for row in source[key]}
    physical = {block.offset: block.slot_index - 1 for block in package.curve_blocks}
    slots = set(physical.values())
    lists = list(chains(memory, memory.word(memory.entry + 4)))
    for chain in lists:
        chain['slots'] = [number - 2 for number in chain['engine_numbers']]
        if not slots.issuperset(chain['slots']):
            raise ValueError('No independent curve for chain')
        chain['sequence_names'] = [[records[t[s + 1]] for t in tables[:4]
                                    if s + 1 < len(t) and t[s + 1] != 0xffffffff]
                                   for s in chain['slots']]

    calls = defaultdict(list)
    for logical_id, site in immediate_calls(memory.read(0x10230, 0xd59eec), 0x10230, 0x2d2f50):
        calls[logical_id].append(site)

    def motion(slot):
        # 0x413020 and 0x2d2604 both subtract one from the engine number.
        index = slot + 1
        ids = [t[index] if index < len(t) else None for t in tables[:4]]
        return dict(engine_number=slot + 2, sequence_slot=index,
                    sequence_records=[None if n == 0xffffffff else n for n in ids],
                    control_address=hex(package.slots[-2].start + package.curve_index.entry_offsets[slot]),
                    control_flags=hex(groups[slot][0]))

    anonymous, empty = [], []
    for row in source['unnamed_segments']:
        slot = row['source_slot']
        entry = motion(slot)
        if any(n is not None for n in entry['sequence_records']):
            raise ValueError('Unexpected sequence record on anonymous slot')
        ids = sorted({cell['logical_id'] for cell in row['cells']})
        anonymous.append(dict(slot=slot, **entry, logical_ids=ids,
                              immediate_sites={i: calls[i] for i in ids if calls[i]}))
    for row in source['unresolved_states']:
        slot = row['sequence_package_slot'] - 1
        entry = motion(slot)
        if row['record'] != entry['sequence_records'][row['sequence_table']] or row['storage_bytes']:
            raise ValueError('Unexpected state binding')
        other = physical[package.slots[slot + 1].start]
        empty.append(dict(slot=slot, name=row['name'], **entry,
                          shared_curve_slot=other, shared_curve_motion=motion(other),
                          same_control_group=groups[slot] == groups[other]))
    selected = {s for c in lists for s in c['slots']}
    # The initial, shifted and second ranges are contiguous in this image.
    numbers = struct.unpack('>511H', memory.read(0xeaaf9c, 511 * 2))
    selected.update(number - 2 for number in numbers if number > 1)
    return dict(executable_sha256=BUILD, package_sha256=source['package_sha256'],
                sequence_sha256=source['sequence_sha256'], chains=lists,
                turns=turn_dispatch(memory, package, memory.word(memory.entry + 4)),
                selected_count=len(selected), outside_scanned_tables=sorted(slots - selected),
                anonymous=anonymous, zero_span=empty,
                scope='Static PPU paths for pair zero. Immediate sites are conditional on table '
                      'selection and control flow. Shared curve addresses do not transfer names.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--kb-root', type=Path, default=Path('game_files/decompressed/KB'))
    parser.add_argument('--json', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.elf, args.kb_root)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
