"""Decode the event tracks of every qstm block and account for every byte.

Layout from the PS3 loader (0x5fe9e0-0x5feb78) and reader (0x4e88dc). The body
starts at +0x80:

    u32 last_frame, u32 track_count,
    u8[32] track index by type (0xff: absent), indexed with ``type ^ 3``,
    u32 offset of the u32[track_count] track offset table.

A track is six words (type, 0, flags, flags, event byte size, 0) followed by
events: one word with the high bit set for a single frame, or two words for a
frame range. A size of four with no data is an empty track.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from tools.conversion.motion.sequence import parse_motion_sequence

BODY = 0x80


def parse_tracks(raw: bytes) -> dict:
    """Strictly decode one qstm block; reject any unexplained non-zero byte."""
    if raw[:4] != b'qstm':
        raise ValueError('not a qstm block')
    covered = bytearray(len(raw))

    def read(offset, fmt):
        size = struct.calcsize(fmt)
        if offset < 0 or offset + size > len(raw):
            raise ValueError(f'qstm read out of bounds at 0x{offset:x}')
        covered[offset:offset + size] = b'\x01' * size
        return struct.unpack_from(fmt, raw, offset)

    read(0, '>4I')  # magic, version, two constant words
    read(0x28, '>Q')  # resource timestamp
    last_frame, count = read(BODY, '>2I')
    by_type = read(BODY + 8, '32B')
    table, = read(BODY + 40, '>I')
    offsets = read(BODY + table, f'>{count}I')
    tracks = []
    for index, offset in enumerate(offsets):
        start = BODY + offset
        kind, zero_a, flags_a, flags_b, size, zero_b = read(start, '>6I')
        if zero_a or zero_b or kind > 31 or by_type[kind ^ 3] != index:
            raise ValueError(f'unexpected track header at 0x{start:x}')
        end = BODY + offsets[index + 1] if index + 1 < count else len(raw)
        events = []
        if start + 24 + size <= end:
            cursor = start + 24
            stop = cursor + size
            while cursor + 4 <= stop:
                word, = read(cursor, '>I')
                if word & 0x80000000:
                    events.append([word & 0x7fffffff])
                    cursor += 4
                elif cursor + 8 <= stop:
                    events.append([word, read(cursor + 4, '>I')[0]])
                    cursor += 8
                elif word == 0:
                    cursor += 4
                else:
                    raise ValueError(f'truncated event at 0x{cursor:x}')
        elif size != 4:
            raise ValueError(f'track data overruns at 0x{start:x}')
        tracks.append(dict(type=kind, flags=[flags_a, flags_b], events=events))
    if sorted(x for x in by_type if x != 255) != list(range(count)):
        raise ValueError('track type table does not match the track count')
    if any(byte and not used for byte, used in zip(raw, covered)):
        raise ValueError('unexplained non-zero qstm bytes')
    return dict(last_frame=last_frame, tracks=tracks)


def inspect(kb_root: Path) -> dict:
    blocks = 0
    events = late = 0
    types, flags = Counter(), Counter()
    for path in sorted((kb_root / 'motionSequence').glob('chr*/chr*')):
        for record in parse_motion_sequence(path)[1]:
            state = parse_tracks(record.qstm.raw)
            blocks += 1
            for track in state['tracks']:
                types[track['type']] += 1
                flags.update(track['flags'])
                for event in track['events']:
                    events += len(event)
                    late += sum(frame > state['last_frame'] for frame in event)
    return dict(blocks=blocks, track_types=dict(sorted(types.items())),
                distinct_flag_words=len(flags), event_frames=events,
                event_frames_after_last_frame=late)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--kb-root', type=Path, default=Path('game_files/decompressed/KB'))
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    text = json.dumps(inspect(args.kb_root), indent=2) + '\n'
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text, encoding='utf-8')
    print(text, end='')
