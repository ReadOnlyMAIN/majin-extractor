"""Cross-check unnamed chr100 curves against PS3 selection cells and named variants."""
from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path
import re
import struct

from research.motion_name_probe import inspect as inspect_names
from research.player_motion_selection_probe import inspect as inspect_selection
from tools.conversion.motion.curves import decode_curve_block
from tools.conversion.motion.layout import decode_transform_layout
from tools.conversion.motion.package import parse_motion_package
from tools.extraction.pak_extractor import indexed_resources
from tools.research.tar_cpu_inspect import ElfMemory


def animated_groups(package, block):
    layout = decode_transform_layout(decode_curve_block(block), package.skeleton.bone_count)
    return {(group.joint, group.path): tuple(
        (t.mode, tuple(t.frames), tuple(t.values), tuple(t.auxiliaries)) for t in group.tracks)
        for group in layout.groups if any(t.mode in (6, 7) for t in group.tracks)}


def inspect(elf, root):
    selection = inspect_selection(elf, root)
    memory = ElfMemory(elf.read_bytes())
    report = inspect_names(root, 'chr100')
    package = parse_motion_package(Path(report['source_package']))
    blocks = {b.slot_index - 1: b for b in package.curve_blocks}
    raw = Path(report['source_package']).read_bytes()
    pairs = int(selection['pointer_pair_array'], 16)
    first, second, _, _, following = struct.unpack('>5I', memory.read(pairs, 20))
    for pc, word in ((0x2B6CC4, 0x8122E63C), (0x2B6CCC, 0x9123199C),
                     (0x2B6CDC, 0x8122E63C), (0x2B6CEC, 0x9123199C)):
        if memory.word(pc) != word:
            raise ValueError('Unexpected first-table switch')
    if memory.word(memory.word(memory.entry + 4) - 6596) != first:
        raise ValueError('First-table pointers disagree')
    # The next pointer bounds the second scan, not the set of reachable IDs.
    if (second - first, following - second) != (388, 634):
        raise ValueError('Unexpected selection table spacing')
    cells = defaultdict(list)
    by_id = defaultdict(dict)
    for table, start, count, base in (('first', first, 98, 1),
                                     ('shifted', first + 196, 96, 1),
                                     ('second', second, 317, 100)):
        for i in range(count):
            address = start + 2 * i
            number, = struct.unpack('>H', memory.read(address, 2))
            if number <= 1:
                continue
            slot = number - 2
            offset = 0x80 + struct.unpack_from('>I', raw, 0x80 + 4 * number)[0]
            if slot not in blocks or blocks[slot].offset != offset:
                raise ValueError(f'No independent payload for cell {address:#x}')
            by_id[base + i][table] = slot
            cells[slot].append(dict(table=table, logical_id=base + i,
                                    address=hex(address), engine_number=number))
    named = defaultdict(list)
    for row in report['named_bindings']:
        named[row['source_slot']].append(row['name'])
    signatures = {slot: animated_groups(package, b) for slot, b in blocks.items()}
    for row in report['unnamed_segments']:
        slot = row['source_slot']
        row['cells'] = cells.get(slot, [])
        row['named_counterparts'] = []
        counterparts = defaultdict(set)
        for cell in row['cells']:
            logical_id = cell['logical_id']
            for other in by_id[logical_id].values():
                if other in named:
                    counterparts[other].add(logical_id)
        for other, shared in counterparts.items():
            if blocks[slot].header[2:] != blocks[other].header[2:]:
                continue
            common = signatures[slot].items() & signatures[other].items()
            row['named_counterparts'].append(dict(
                slot=other, names=named[other], logical_ids=sorted(shared),
                matching_animated_groups=len(common), source_groups=len(signatures[slot]),
                counterpart_groups=len(signatures[other])))
    for row in report['unresolved_states']:
        slot = row['sequence_package_slot'] - 1
        left, right = struct.unpack_from('>II', raw, 0x80 + 4 * (slot + 2))
        row.update(storage_bytes=right - left, cells=cells.get(slot, []))
    report.update(executable_sha256=selection['executable_sha256'],
                  selected_physical_slots=len(cells),
                  scope='First IDs 1-98, shifted 1-96, second 100-416. Static cells only. '
                        'Counterpart names belong to other slots and are not aliases.')
    return report


def scan_archives(root):
    """Include nested PAKs and repeated paths that a flat extraction can lose."""
    result = dict(archives=0, resources=0, names=[])
    pattern = re.compile(rb'c100_[0-9]{4}_[a-z0-9_]+', re.I)
    wide = re.compile(rb'c\x001\x000\x000\x00_(?:\x00[a-z0-9_])+', re.I)

    def visit(data, path):
        if data.startswith(b'\x00kap'):
            result['archives'] += 1
            for name, _, payload in indexed_resources(data):
                result['resources'] += 1
                visit(payload, path + '/' + name)
            return
        lower = data.lower()
        hits = pattern.findall(data) if b'c100_' in lower else []
        if b'c\x001\x000\x000\x00_' in lower:
            for match in wide.finditer(data):
                hits.extend(pattern.findall(match[0][::2]))
        if hits:
            result['names'].append(dict(path=path, literals=[h.decode('ascii') for h in hits]))

    for path in sorted(root.rglob('*.pak')):
        visit(path.read_bytes(), str(path.relative_to(root)))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--kb-root', type=Path, default=Path('game_files/decompressed/KB'))
    parser.add_argument('--pak-root', type=Path)
    parser.add_argument('--json', type=Path, required=True)
    args = parser.parse_args()
    report = inspect(args.elf, args.kb_root)
    if args.pak_root:
        report['archive_scan'] = scan_archives(args.pak_root)
    args.json.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
