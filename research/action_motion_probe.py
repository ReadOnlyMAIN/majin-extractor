"""Trace which actions of KB/data/action/KBAction play each character motion.

This research probe does not rename animations or modify an export. Names of
sibling motions describe the action that plays an anonymous segment; they are
context, not the name of that segment.

Code path (PS3): the action interpreter at 0x20444c sends command 0x200a to
virtual method +492, 0x1ed760 reads the motion number at command+8 and passes it
through 0x2b8468 and 0xbfd770, the motion change also used by the player.
Motion number N is package slot N-1, i.e. exported segment N-2.

The character -> action table link comes from LinkCharaData and is inferred
from the data alone. It is accepted only for pairs where every command of the
table addresses a curve or a named record of that character.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import struct

from research.player_dispatch_probe import BUILD
from tools.conversion.motion.package import parse_motion_package
from tools.conversion.motion.sequence import (duration_frames_of, parse_motion_sequence,
                                              parse_sequence_index)
from tools.research.tar_cpu_inspect import ElfMemory

PLAY_MOTION = 0x200a
GUARDS = {
    0x2044e0: 0x2f85200b, 0x2044ec: 0x2f852009,  # the case between both is 0x200a
    0x2044f8: 0x81230000, 0x204504: 0x816901ec, 0x204518: 0x4e800421,  # call +492
    0x1ed7c8: 0x83240008, 0x1ed858: 0x7f2407b4, 0x1ed864: 0x480cac05,  # N -> 0x2b8468
    0x2b84d8: 0x48945299,  # 0x2b8468 -> 0xbfd770
}
METHOD_SLOT, METHOD = 492, 0x1ed760
VTABLES = (0xe08bb8, 0xe09078, 0xe09310, 0xe09538, 0xe097d0, 0xe0d298)


def verify_executable(path: Path) -> str:
    data = path.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    if digest != BUILD:
        raise ValueError('Unsupported PS3 executable')
    memory = ElfMemory(data)
    for address, word in GUARDS.items():
        if memory.word(address) != word:
            raise ValueError(f'unexpected instruction at 0x{address:x}')
    for table in VTABLES:
        if memory.word(memory.word(table + METHOD_SLOT)) != METHOD:
            raise ValueError(f'unexpected virtual method in table 0x{table:x}')
    return digest


def words_of(data: bytes) -> tuple[int, ...]:
    return struct.unpack(f'>{len(data) // 4}I', data[:len(data) // 4 * 4])


def parse_entries(body: bytes, table: int, count: int) -> list[bytes]:
    result = []
    for index in range(count):
        offset, size = struct.unpack_from('>2I', body, table + 8 * index)
        if offset + size > len(body):
            raise ValueError('container entry out of bounds')
        result.append(body[offset:offset + size])
    return result


def parse_action_table(data: bytes) -> list[tuple[int, int]]:
    """Return (action index, motion number) for every play-motion command."""
    if data[:4] != b'\0TCA':
        raise ValueError('not an action table')
    words = words_of(data)
    count = words[4]
    # The offset table is the first run whose first entry points just past it.
    start = next(i for i in range(8, len(words) - count)
                 if words[i] != 0xffffffff and words[i] == 4 * (i + count))
    offsets = list(words[start:start + count])
    if offsets != sorted(offsets):
        raise ValueError('unordered action records')
    commands = []
    for action, offset in enumerate(offsets):
        end = offsets[action + 1] if action + 1 < count else len(data)
        for i in range(offset // 4, end // 4 - 2):
            if words[i] == PLAY_MOTION:
                if words[i + 1] != 10:
                    raise ValueError('unexpected play-motion command layout')
                commands.append((action, words[i + 2]))
    return commands


def parse_links(link: bytes, motion_paths: list[str]) -> Counter:
    """Count (action table, character) pairs of the 17-word character records."""
    if link[:4] != b'DHCL':
        raise ValueError('not a character link table')
    words = words_of(link)
    pairs = Counter()
    for start in range(0x10, len(words) - 16, 17):
        record = words[start:start + 17]
        if record[12] >= len(motion_paths):
            continue
        for table in (record[5], record[6], record[8]):
            if table < 64:
                pairs[table, motion_paths[record[12]].split('/')[0]] += 1
    return pairs


def motion_slots(kb: Path, name: str) -> dict[int, dict]:
    package = parse_motion_package(kb / 'motionPackage' / name / 'BigEndian' / name)
    sequence = kb / 'motionSequence' / name / name
    records = parse_motion_sequence(sequence)[1]
    index = parse_sequence_index(sequence)
    curves = {block.slot_index: block for block in package.curve_blocks}
    result = {}
    for slot in range(1, len(package.slots)):
        related = [records[i] for i in index.records_for_slot(slot)]
        block = curves.get(slot)
        frames = int.from_bytes(block.header[2:], 'big') - 1 if block else None
        result[slot] = dict(curve=block is not None, recorded=bool(related),
                            names=[r.short_name for r in related
                                   if duration_frames_of(r) == frames])
    return result


def inspect(elf: Path, kb: Path) -> dict:
    digest = verify_executable(elf)

    def body(path):
        return (kb / 'data' / path).read_bytes()[0x80:]

    actions = body('action/KBAction')
    header = words_of(actions[:24])
    tables = [parse_action_table(entry)
              for entry in parse_entries(actions, header[3], header[2])]
    paths = body('data_base/PathCharaMotion')
    header = words_of(paths[:24])
    motion_paths = [entry.rstrip(b'\0').decode('ascii')
                    for entry in parse_entries(paths, header[3], header[2])]

    pairs = parse_links(body('data_base/LinkCharaData'), motion_paths)
    characters, accepted, rejected = {}, defaultdict(list), []
    for (table, name), records in sorted(pairs.items()):
        if not (kb / 'motionSequence' / name / name).is_file():
            continue
        if name not in characters:
            characters[name] = motion_slots(kb, name)
        slots = characters[name]
        invalid = sum(not (slots.get(n - 1, {}).get('curve') or
                           slots.get(n - 1, {}).get('recorded')) for _, n in tables[table])
        if invalid:
            rejected.append(dict(table=table, character=name, records=records,
                                 commands=len(tables[table]), invalid=invalid))
        else:
            accepted[name].append(table)

    report = {}
    for name, slots in sorted(characters.items()):
        anonymous = {s for s, i in slots.items() if i['curve'] and not i['names']}
        contexts = defaultdict(list)
        for table in accepted[name]:
            groups = defaultdict(list)
            for action, number in tables[table]:
                groups[action].append(number - 1)
            for action, group in groups.items():
                named = sorted({n for s in group for n in slots.get(s, {}).get('names', [])})
                for slot in sorted(anonymous.intersection(group)):
                    contexts[f'segment_{slot - 1:03d}'].append(
                        dict(table=table, action=action, named_in_same_action=named))
        report[name] = dict(tables=accepted[name], anonymous=len(anonymous),
                            selected=len(contexts), segments=dict(sorted(contexts.items())))
    return dict(executable_sha256=digest, characters=report, rejected_pairs=rejected,
                anonymous=sum(c['anonymous'] for c in report.values()),
                selected=sum(c['selected'] for c in report.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elf', type=Path, required=True)
    parser.add_argument('--kb-root', type=Path, default=Path('game_files/decompressed/KB'))
    parser.add_argument('--json', type=Path, required=True)
    args = parser.parse_args()
    result = inspect(args.elf, args.kb_root)
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    for name, row in result['characters'].items():
        print(f"{name}: {row['selected']}/{row['anonymous']} anonymous segments, "
              f"tables {row['tables']}")
    print(f"total: {result['selected']}/{result['anonymous']}")
