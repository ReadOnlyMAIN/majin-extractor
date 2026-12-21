"""Export PS3 VPC sequences without assuming a target rendering engine."""

import argparse
import json
import math
import struct
from pathlib import Path

from .menu_effects import texture_index


def _read(data, offset, fmt):
    if offset < 0 or offset + struct.calcsize(">" + fmt) > len(data):
        raise ValueError(f"Truncated VPC field at {offset:#x}")
    return struct.unpack_from(">" + fmt, data, offset)


def _offsets(data, table):
    count, = _read(data, table, "I")
    if count > len(data) // 4:
        raise ValueError("Invalid SQB directory")
    return _read(data, table + 4, f"{count}I")


def _records(data, offsets, lower, end):
    stops = iter([p for p in offsets if p][1:] + [end])
    for start in offsets:
        if start == 0:
            yield None
            continue
        stop = next(stops)
        if not lower <= start < stop <= end:
            raise ValueError("Invalid SQB record bounds")
        yield data[start:stop]


def _curve(record, pool):
    # The second controller may insert two words before its first RGBA key.
    index, = _read(record, 0x13c, "I")
    frames, = _read(record, 0x5a, "H")
    mode = record[0x13a]
    if record[0x138] != 8 or mode not in (2, 4) or record[0x139] not in (0, 1):
        return None
    start = 4 * (index + 2 * record[0x139])
    stride = mode * 2
    if not index or start + (frames + 1) * stride > len(pool):
        return None
    keys = []
    for frame in range(frames + 1):
        pos = start + stride * frame
        key = list(pool[pos:pos + 4])
        if mode == 4:
            size, extra = _read(pool, pos + 4, "ee")
            if not math.isfinite(size) or not math.isfinite(extra):
                return None
            key.extend((size, extra))
        keys.append(key)
    return keys


def decode_sequence(data, textures):
    if data[:4] != b"sqb " or _read(data, 8, "I")[0] != len(data):
        raise ValueError("Invalid SQB header")
    nodes, shapes, refs, _, _, pool_start, end = _read(data, 0x88, "7I")
    if not 0xa4 <= nodes < shapes < refs <= pool_start <= end <= len(data):
        raise ValueError("Invalid SQB sections")
    # Shapes are adjacent to the nodes, after the curve pool in the file.
    node_offsets = _offsets(data, nodes)
    shape_offsets = _offsets(data, shapes)
    first_node = next(filter(None, node_offsets), end)
    first_shape = next(filter(None, shape_offsets), first_node)
    if not pool_start <= first_shape <= first_node <= end:
        raise ValueError("Invalid SQB key pool")
    pool = data[pool_start:first_shape]
    sprites = []
    for shape in _records(data, shape_offsets, first_shape, first_node):
        if shape is None:
            sprites.append(None)
            continue
        sprite = {"raw": shape.hex()}
        if len(shape) in (112, 116) and shape[4] < len(textures):
            sprite.update(texture=textures[shape[4]], uv_rect=_read(shape, 16, "4f"),
                          vertices=_read(shape, 52, "12f"))
        sprites.append(sprite)
    records = []
    for record in _records(data, node_offsets, first_node, end):
        if record is None:
            records.append(None)
            continue
        parent, _, _, _, kind = _read(record, 0, "5B")
        node = {"parent": None if parent == 255 else parent, "type": kind, "raw": record.hex()}
        if kind == 1 and len(record) == 84 and record[0x34] == 6:
            node["position"] = _read(record, 0x3c, "3f")
        if kind == 2 and len(record) == 96:
            node["parameters"] = _read(record, 0x2c, "12f")
        if kind == 5 and len(record) == 352:
            count, duration = _read(record, 0x58, "2H")
            node.update(shape=record[0xe4], count_hint=count, duration_ticks=duration,
                        loop_hint=_read(record, 0x60, "2H"), blend_bytes=list(record[0xe8:0xea]),
                        scale_hint=_read(record, 0x144, "f")[0],
                        motion_parameters=_read(record, 0x94, "5f"), keys=_curve(record, pool))
        records.append(node)
    return {"textures": textures, "shapes": sprites, "nodes": records, "pool_hex": pool.hex()}


def sequences(data, ids=None):
    """Yield (effect ID, decoded sequence) pairs in bank order."""
    try:
        _, effects = texture_index(data)
    except (struct.error, IndexError) as error:
        raise ValueError("Truncated VPC directory") from error
    table = 128 + _read(data, 0xa8, "I")[0]
    if ids and set(ids) - effects.keys():
        raise ValueError(f"Unknown effects: {sorted(set(ids) - effects.keys())}")
    for i, effect in enumerate(effects):
        if ids and effect not in ids:
            continue
        offset = table + _read(data, table + 20 + i * 12, "I")[0]
        size, = _read(data, offset + 8, "I")
        yield effect, decode_sequence(data[offset:offset + size], effects[effect])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bank", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--effect", action="append", type=int)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for effect, sequence in sequences(args.bank.read_bytes(), args.effect):
        payload = {"version": 1, "effect": effect, **sequence}
        (args.out / f"{effect}.json").write_text(json.dumps(payload, allow_nan=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
