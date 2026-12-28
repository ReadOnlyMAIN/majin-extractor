"""Extract map LPT, SQB tracks and VTG meshes, then bake Godot resources."""

import argparse
import json
import math
import re
import shutil
import struct
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from ..extraction.pak_extractor import indexed_resources
from .chr300_vfx import sequence
from .menu_effects import decode, texture_index
from .vpc import sequences

@dataclass(frozen=True)
class MapProfile:
    number: int
    shared_banks: tuple[str, ...] = ("common", "sky999")
    mesh_slots: dict[tuple[int, int], int] = field(default_factory=dict)
    morph_pairs: dict[int, int] = field(default_factory=dict)

    @property
    def name(self):
        return f"map{self.number:03d}"

    @property
    def target(self):
        return Path("original_files/decoded/map") / self.name / "vfx"



HERE = Path(__file__).resolve().parent

# Collision flag of the water surface triangles of a `_hit` mesh: a volume, not a floor.
WATER_FLAG = 0x40000000
# Footstep table entry of a hero wading over a stone floor: motion 40 holds the water
# ripples (surfaces 6 and 7 are tar). Which motion the console picks is inferred.
WATER_STEP = dict(actor=0, motion=40, surface=0)


@dataclass(frozen=True)
class SplashProfile:
    """Common bank sequences played by scripts, without a map placement."""
    number: int
    target: Path
    shared_banks: tuple[str, ...] = ("common",)
    mesh_slots: dict[tuple[int, int], int] = field(default_factory=dict)
    morph_pairs: dict[int, int] = field(default_factory=dict)


def foot_effects(data, actor, motion, surface):
    """Read the sequence of one footstep from KB/effect/footEffect (PPU 0x53ce88).

    The table holds one block of 50 motions per actor kind and one column per surface.
    """
    if data[:4] != b"\0hsc":
        raise ValueError("Expected the footstep effect table")
    columns, rows = struct.unpack_from(">II", data, 128)
    row = 1 + 51 * actor + motion
    if not (0 <= motion < 50 and row < rows and 0 <= surface + 1 < columns):
        raise ValueError("Footstep outside the table")
    offset, = struct.unpack_from(">I", data, 136 + 4 * (row * columns + surface + 1))
    return struct.unpack_from(">I", data, 128 + offset)[0]


def water_triangles(data):
    """Return the water surface triangles of a CGB collision mesh, in metres."""
    if data[:4] != b"\0cgb":
        raise ValueError("Expected a CGB collision mesh")
    _, vertices, _, indices, count, flags = struct.unpack_from(">6I", data, 128)
    triangles = []
    for i in range(count):
        if struct.unpack_from(">I", data, 128 + flags + 4 * i)[0] & WATER_FLAG:
            corners = struct.unpack_from(">3I", data, 128 + indices + 12 * i)
            triangles.append([struct.unpack_from(">3f", data, 128 + vertices + 16 * c) for c in corners])
    return triangles


def placements(data):
    if data[:4] != b"\0lpt":
        raise ValueError("Expected map effect LPT")
    groups = []
    for field in re.finditer(re.escape(bytes.fromhex("5b67880f")), data):
        offset = field.end()
        size, = struct.unpack_from(">I", data, offset)
        value = data[offset + 4:offset + 4 + size]
        if len(value) != size or not value.endswith(b"\0"):
            raise ValueError("Invalid LPT string")
        text = value[:-1].decode("ascii")
        if text.count(",") == 2:
            groups.append({"center": list(map(float, text.split(","))), "values": []})
        elif groups:
            groups[-1]["values"].append(text)
    for group in groups:
        values = group["values"]
        # Known single-effect and multi-effect LPT layouts.
        if len(values) not in (43, 67):
            raise ValueError(f"Unknown LPT layout with {len(values)} fields")
        group["rotation"] = list(map(float, values[0].split(",")))
        group["extent"] = list(map(float, values[-3:]))
        slots = values[2:3] if len(values) == 43 else values[11:-6:5]
        group["effects"] = [int(v) for v in slots if int(v)]
    if not groups or not any(g["effects"] for g in groups):
        raise ValueError("No map effect placements")
    return groups


def geometry_index(bank):
    table = 128 + struct.unpack_from(">I", bank, 0xbc)[0]
    magic, count = struct.unpack_from(">4sH", bank, table)
    if magic != b"pgb ":
        raise ValueError("Missing GOB directory")
    local, refs = {}, {}
    for i, effect in enumerate(texture_index(bank)[1]):
        if i >= count:
            raise ValueError("Missing GOB entry")
        start = table + struct.unpack_from(">I", bank, table + 12 + i * 4)[0]
        magic, length, size = struct.unpack_from(">4sII", bank, start)
        if magic != b"gob " or size != 12 + length * 12:
            raise ValueError("Invalid GOB entry")
        refs[effect] = []
        for j in range(length):
            key, offset = struct.unpack_from(">H6xI", bank, start + 12 + j * 12)
            refs[effect].append(key & 0x7fff)
            if not key & 0x8000:
                local[key] = offset
    return local, refs


def geometry(vtg, offset):
    start = 128 + struct.unpack_from(">I", vtg, 140)[0] + offset
    magic, length, stride, mode, flags, count, faces, size = struct.unpack_from(
        ">4s8xIH2B3H", vtg, start)
    if magic != b"gob " or stride != 24 or flags != 15 or mode not in (0, 3):
        raise ValueError("Unsupported GOB vertex format")
    base = start + 64
    vertices = [struct.unpack_from(">3e10x4B2e", vtg, base + i * stride) for i in range(count)]
    indices = list(range(count))
    if mode == 3:
        strip = struct.unpack_from(f">{size}H", vtg, base + length)
        indices = []
        for i in range(size - 2):
            a, b, c = strip[i:i + 3]
            if len({a, b, c}) == 3:
                indices.extend((b, a, c) if i % 2 else (a, b, c))
    if len(indices) != 3 * faces or max(indices) >= count:
        raise ValueError("Invalid GOB triangle count or index")
    return {"vertices": vertices, "indices": indices}


def slots(data, offset, ids):
    table, = struct.unpack_from(">I", data, offset)
    size, = struct.unpack_from(">I", data, table)
    result = {}
    for i in range(size):
        if struct.unpack_from(">I", data, table + 4 + 12 * i)[0]:
            result[str(i)] = ids[len(result)]
    if len(result) != len(ids):
        raise ValueError("Inconsistent SQB resource slots")
    return result


def surface_textures(raw, texture_slots):
    """Return the highlight and normal textures of a mesh node.

    The draw routine binds byte 241 as a highlight ramp when byte 269 enables it
    (PPU 0x57ada4), and byte 240 as a normal map when byte 274 selects a lit
    program (PPU 0x566f3c). The highlight also depends on a run time light, which
    is assumed to be present.
    """
    return dict(highlight=texture_slots.get(str(raw[241])) if raw[269] else None,
                normal=texture_slots.get(str(raw[240])) if raw[274] else None)


def extract(root, out, profile, splashes=None, kb=None, source=None):
    """Write the sources of the placed effects, or of the given splash sequences."""
    kb = kb or root / "decompressed/KB"
    source = source or root / "package/PS3_GAME/USRDIR/finalizedPS3/KB/vfx"
    water = []
    if splashes:
        groups = [{"center": [0, 0, 0], "extent": [0, 0, 0], "effects": list(splashes)}]
        names = profile.shared_banks
    else:
        groups = placements((kb / f"data/map/map{profile.number:04d}/effect").read_bytes())
        names = (*profile.shared_banks, profile.name)
        collision = kb / f"map/{profile.name}/{profile.name}_hit"
        if collision.is_file():
            water = water_triangles(collision.read_bytes())
    ids = {i for group in groups for i in group["effects"]}
    textures, meshes, effects = {}, {}, {}
    for name in names:
        # Map and character banks live in the KB, resident banks on the disc.
        if (kb / f"vfx/kb_{name}.resource_5e36d32b").is_file():
            bank, pixels = [(kb / f"vfx/kb_{name}.resource_{suffix}").read_bytes()
                            for suffix in ("5e36d32b", "6236d9f3")]
        else:
            bank, pixels = [(source / f"kb_{name}.{suffix}").read_bytes() for suffix in ("vpc", "vtg")]
        records, directory = texture_index(bank)
        offsets, refs = geometry_index(bank)
        textures.update({k: (pixels, v) for k, v in records.items()})
        meshes.update({k: (pixels, v) for k, v in offsets.items()})
        selected = ids.intersection(directory)
        if not selected:
            continue
        for number, seq in sequences(bank, selected):
            if number in effects:
                raise ValueError(f"Ambiguous effect {number} in multiple banks")
            data = sequence(bank, number)
            texture_slots = slots(data, 0x90, seq["textures"])
            for shape in filter(None, seq["shapes"]):
                raw = bytes.fromhex(shape["raw"])
                shape["texture"] = texture_slots[str(raw[4])]
                shape["regions"] = [struct.unpack_from(">4f", raw, 16 + 100 * frame)
                                    for frame in range(int.from_bytes(raw[:2], "big"))]
                shape["vertices"] = struct.unpack_from(">12f", raw, 52)
            mesh_slots = slots(data, 0x94, refs[number])
            for node in filter(None, seq["nodes"]):
                if node["type"] == 6:
                    raw = bytes.fromhex(node["raw"])
                    mesh_slot = profile.mesh_slots.get((number, raw[228]), raw[228])
                    model = mesh_slots[str(mesh_slot)]
                    # Slots 16 to 30 name engine render targets (PPU 0x569e7c): the mesh
                    # samples the screen and only distorts it.
                    screen = 16 <= raw[238] <= 30
                    # The next slot of a screen mesh holds the texture offsetting the screen.
                    # Byte 273 selects the program (PPU 0x592bc0): 1 blends two
                    # textures, 2 blends their colours and alphas with two weights,
                    # 3 offsets the first one with the second. 4 runs the program of 3
                    # (PPU 0x57b03c) but gives the normal map its own offset (0x592de8).
                    second = texture_slots.get(str(raw[239]))
                    mode = 0 if screen or raw[273] not in (1, 2, 3, 4) else raw[273]
                    if mode in (2, 4) and second is None:
                        mode = 0
                    node["relief_channel"] = {3: 17, 4: 18}.get(mode)
                    mode = min(mode, 3)
                    # The game code stretches these meshes between two points (PPU 0x57b838).
                    node["stretch"] = raw[268] == 1
                    node.update(model=model, screen=screen, uv_mode=mode,
                                texture=texture_slots.get(str(raw[239 if screen else 238])),
                                second=second if mode else None,
                                **({} if screen else surface_textures(raw, texture_slots)))
                if node["type"] == 1:
                    node.update(transform(bytes.fromhex(node["raw"])))
                if node["type"] == 2:
                    node["emitter"] = emitter(seq, node)
                if node["type"] in (4, 5, 6):
                    node["tracks"] = track(seq, node)
                    node.pop("keys", None)
            effects[number] = dict(seq, bank=name, meshes=refs[number],
                                   texture_slots=texture_slots,
                                   mesh_slots=mesh_slots)
    if ids != effects.keys():
        raise ValueError(f"Unresolved sequences {ids - effects.keys()}")
    out.mkdir(parents=True, exist_ok=True)
    for key in sorted({k for s in effects.values() for k in s["textures"]}):
        decode(*textures[key]).save(out / f"{key}.png")
    models = {k: geometry(*meshes[k]) for s in effects.values() for k in s["meshes"]}
    payload = {"map": profile.number, "groups": groups, "effects": effects, "models": models,
               "morph_pairs": profile.morph_pairs, "target": profile.target.as_posix(),
               "one_shot": bool(splashes), "water": water}
    (out / "source.json").write_text(json.dumps(payload, allow_nan=False, indent=2))


def controller(raw, pool, offset, duration, rgba=False):
    """Expand constant, linear and sampled channels in ascending SQB mask order."""
    active, sampled = struct.unpack_from(">II", raw, offset - 16)
    channels, pairs, stride, _, word = struct.unpack_from(">4BI", raw, offset)
    linear = active & ~sampled
    width = sampled.bit_count() + int(rgba and sampled & 1)
    if active >> channels or sampled & ~active or pairs != linear.bit_count() or stride != width + width % 2:
        raise ValueError(f"Inconsistent SQB masks at {offset:#x}")
    start = word * 4
    first = start + pairs * 8
    if first + (duration + 1) * stride * 2 > len(pool):
        raise ValueError("Invalid animation track")
    defaults = list(struct.unpack_from(f">{channels}f", raw, offset + 8))
    if rgba:
        defaults[0] = list(raw[offset + 8:offset + 12])
    rows = [defaults.copy() for _ in range(duration + 1)]
    for channel in range(channels):
        bit = 1 << channel
        if linear & bit:
            base, slope = struct.unpack_from(">2f", pool, start)
            for tick, row in enumerate(rows):
                row[channel] = base + tick * slope
            start += 8
        elif sampled & bit:
            color = rgba and channel == 0
            for tick, row in enumerate(rows):
                pos = first + tick * stride * 2
                row[channel] = list(pool[pos:pos + 4]) if color else struct.unpack_from(">e", pool, pos)[0]
            first += 4 if color else 2
    return rows


def transform(raw):
    """Read the position, Euler rotation (radians) and character joints of a type 1 node.

    Binding 2 follows the first joint, 4 stretches a mesh from the first to the second and
    6 from a single joint. The other values are kept as they are.
    """
    values = struct.unpack_from(">10f", raw, 44)
    first, _, second = struct.unpack_from(">3H", raw, 30)
    return {"position": list(values[4:7]), "rotation": list(values[7:10]),
            "binding": raw[19], "joints": [first, second] if raw[19] == 4 else [first]}


def emitter(seq, node):
    """Read the 13 channel emitter controller of a type 2 node (PPU 0x55d474)."""
    raw = bytes.fromhex(node["raw"])
    values = controller(raw, bytes.fromhex(seq["pool_hex"]), 36, 0)[0]
    if len(values) != 13:
        raise ValueError("Unsupported emitter layout")
    return {"values": values, "scale_mode": raw[16], "direction_mode": raw[17]}


def spawn(raw, pool, kind):
    """Read the values a particle draws at birth (PPU 0x55cd80, 0x581838, 0x57b7c8).

    The random scale is added to the scale tracks, the random Euler angles to the
    rotation tracks. Type 4 uses another layout that is not converted.
    """
    offset, mode = {5: (0x108, 233), 6: (0x12c, 232)}.get(kind, (None, None))
    values = controller(raw, pool, offset, 0)[0] if offset else []
    values = list(values[:6]) + [0.0] * (6 - len(values[:6]))
    return dict(scale=values[:3], rotation=values[3:] if raw[3] else [0.0] * 3,
                # Axis combination of the scale values and order against the rotation.
                scale_mode=raw[mode] if mode else 0,
                scale_first=kind != 5 or not raw[234],
                flip=raw[239] & 7 if kind == 5 else 0,
                uv_flip=raw[240] & 3 if kind == 5 else 0)


def track(seq, node):
    raw = bytes.fromhex(node["raw"])
    pool = bytes.fromhex(seq["pool_hex"])
    kind = node["type"]
    count, duration = struct.unpack_from(">2H", raw, 88)
    offset = {4: 0x118, 5: 0x138, 6: 0x15c}[kind]
    appearance = controller(raw, pool, offset, duration, True)
    dynamics = controller(raw, pool, 0xbc, duration)
    motion = controller(raw, pool, 0x8c, duration)
    # Mesh particles with byte 74 set wrap from the tick at 0x5e back to the one at
    # 0x60, forever when byte 75 is zero (PPU 0x563240, 0x564ecc).
    end, start = struct.unpack_from(">2H", raw, 94)
    return dict(spawn=spawn(raw, pool, kind), count=count, duration=duration,
                appearance=appearance, dynamics=dynamics,
                motion=motion, mask=struct.unpack_from(">I", raw, offset - 16)[0],
                blend=list(raw[18:21]), billboard=raw[229], axes=raw[231], align=raw[86],
                life_extra=raw[66], emission=raw[65], priority=raw[23], loop=(start, end), looping=bool(raw[74] and not raw[75]))


def blend_mode(blend):
    """Translate the node blend byte (PPU 0x565fdc) to a Godot render mode."""
    mode, source, destination = blend
    # Mode 2 indexes the GL factor table at 0xd70878.
    factors = (0, 1, 0x302, 0x300, 0x306, 0x303, 0x301, 0x304)
    # Mode 1 is opaque. The mix shader keeps it opaque where the texture is.
    modes = {0: "mix", 1: "mix", 3: "mix", 4: "add"}
    if mode in modes:
        return modes[mode]
    if mode == 2 and max(source, destination) < len(factors):
        pair = factors[source], factors[destination]
        known = {(0x302, 0x303): "mix", (0x302, 1): "add", (0x306, 0): "mul", (0, 0x300): "mul"}
        if pair in known:
            return known[pair]
    raise ValueError(f"Unsupported SQB blend {blend}")


def animation_keys(node):
    """Bake six RGBA texels per tick. Lengths are in metres."""
    tracks = node["tracks"]
    kind = node["type"]
    travel = fall = 0.0
    keys = []
    for tick, (appearance, dynamics) in enumerate(zip(tracks["appearance"], tracks["dynamics"])):
        value = appearance + [0.0] * (20 - len(appearance))
        x = value[1]
        if kind == 4:
            y = z = x
        else:
            x, y, z = expand_axes(tracks["spawn"]["scale_mode"], value[1:4])
        rotation = value[4:7] if kind != 4 else [0, 0, 0]
        uv = [0] * 4
        if kind == 6:
            # The console subtracts the V scrolls (PPU 0x57c120). Channels 9 and 10
            # move the second texture, which only two texture programs have.
            uv = [value[7], -value[8], *((value[9], -value[10]) if node["uv_mode"] else (0, 0))]
        # Weight of the second texture or strength of its offset (PPU 0x592bc0).
        mix = value[17] if kind == 6 and node["uv_mode"] else 0
        # Mode 2 blends the alpha with its own weight.
        alpha_mix = value[18] if kind == 6 and node["uv_mode"] == 2 else 0
        morph = value[19] if kind == 6 else 0
        # Screen meshes animate the strength of their offset in channel 20.
        strength = value[20] if kind == 6 else 0
        # Gravity adds (channel 0 * elapsed ticks) to the offset on each tick.
        fall += dynamics[0] * tick
        # Channels 11 and 12 scroll the normal map alone (PPU 0x57c284).
        relief = [0, 0, 0]
        if kind == 6:
            channel = node.get("relief_channel")
            relief = [value[11], -value[12], value[channel] if channel else 0]
        keys.append([*appearance[0], x, y, z, travel, *rotation, fall / 100, *uv, morph, strength, mix, alpha_mix,
                     *relief, 0])
        travel += dynamics[1]
    return keys


def ancestry(nodes, node):
    """Return the nearest emitter and transform, plus the particle node emitting it."""
    shape = transform_node = None
    parent = node["parent"]
    while parent is not None:
        ancestor = nodes[parent]
        if ancestor["type"] in (4, 5, 6):
            return shape, None, parent
        if ancestor["type"] == 2 and shape is None:
            shape = ancestor["emitter"]
        if ancestor["type"] == 1:
            transform_node = ancestor
            break
        parent = ancestor["parent"]
    return shape, transform_node, None


def emission_rate(motion):
    return sum(m[0] + m[1] / 2 for m in motion) / len(motion)


def particle_life(node):
    return node["tracks"]["duration"] + node["tracks"]["life_extra"]


def child_emission(nodes, node):
    """Describe the particles emitted once by a parent particle, or None.

    Byte 65 set to 1 ties the emission to the death of the parent (PPU 0x560564). Its
    rate is then zero: the node count is taken as the size of the burst. Otherwise the
    child is born with its parent. Children emitted over the parent life, and the
    children of children, are not converted.
    """
    parent = ancestry(nodes, node)[2]
    carrier = nodes[parent]
    shape, origin, grandparent = ancestry(nodes, carrier)
    tracks, source = node["tracks"], carrier["tracks"]
    if grandparent is not None or not tracks["count"] or emission_rate(source["motion"]) <= 0 or not source["count"]:
        return None
    at_death = tracks["emission"] == 1
    if not at_death:
        lives_on = 2 * tracks["duration"] >= source["duration"]
        if carrier["type"] == 6 or not lives_on or emission_rate(tracks["motion"]) < tracks["count"]:
            return None
    elif source["looping"]:
        return None
    return dict(seed_node=parent, emitter=shape, origin=origin, burst=tracks["count"], at_death=at_death)


def emission(nodes, index, one_shot):
    """Schedule the births of an emitter: slots, ticks between births, wait and period.

    The children of a particle share the schedule of its emitter. Godot spreads the
    births of a burst over one interval, so the whole family waits for the last one.
    """
    node = nodes[index]
    tracks, life = node["tracks"], particle_life(node)
    rate = emission_rate(tracks["motion"])
    longest, wait = life, 0
    # Immortal particles accumulate until the node limit.
    if tracks["looping"] and node["type"] == 6:
        return dict(slots=tracks["count"], interval=0, delay=0, period=life)
    slots = min(tracks["count"], math.ceil(rate * life))
    interval = 1 / rate if one_shot else max(life, slots / rate) / slots
    for child in nodes:
        if child is None or child["type"] not in (4, 5, 6) or ancestry(nodes, child)[2] != index:
            continue
        family = child_emission(nodes, child)
        if family:
            start = life if family["at_death"] else 0
            longest = max(longest, start + particle_life(child))
            wait = max(wait, (family["burst"] - 1) / family["burst"])
    delay = wait * interval
    period = longest + delay
    if not one_shot:
        slots = max(slots, math.ceil(period / interval - 1e-6))
        period = slots * interval
    return dict(slots=slots, interval=interval, delay=delay, period=max(period, slots * interval))


def layers(payload, skipped=None):
    for group in payload["groups"]:
        for number in group["effects"]:
            seq = payload["effects"][str(number)]
            nodes = seq["nodes"]
            for j, node in enumerate(nodes):
                if node is None or node["type"] not in (4, 5, 6):
                    continue

                def skip(reason):
                    if skipped is not None:
                        skipped.append(dict(effect=number, node=j, reason=reason))

                kind = node["type"]
                raw = bytes.fromhex(node["raw"])
                tracks = node["tracks"]
                shape, origin, carrier = ancestry(nodes, node)
                motion = tracks["motion"]
                duration, count = tracks["duration"], tracks["count"]
                parent = child_emission(nodes, node) if carrier is not None else None
                dying = parent is not None and parent["at_death"]
                if not count or not duration or (emission_rate(motion) <= 0 and not dying):
                    skip("never emits")
                    continue
                if carrier is not None and parent is None:
                    skip("emitted over the life of another particle")
                    continue
                timing = emission(nodes, carrier if parent else j, payload["one_shot"])
                if parent:
                    origin = parent["origin"]
                    # The last sibling is born without waiting more than the parent.
                    timing["delay"] -= (parent["burst"] - 1) / parent["burst"] * timing["interval"]
                    source = nodes[carrier]
                    parent.update(keys=animation_keys(source), duration=source["tracks"]["duration"],
                                  life=particle_life(source), speed=source["tracks"]["motion"][0][2:4])
                model, quad, frames = 0, None, 1
                distort = False
                second, uv_mode = None, 0
                highlight = normal = None
                rect = alternate = [0, 0, 1, 1]
                if kind == 6:
                    model = node["model"]
                    texture = node["texture"]
                    distort, uv_mode, second = node["screen"], node["uv_mode"], node["second"]
                    highlight, normal = node.get("highlight"), node.get("normal")
                    if texture is None or (uv_mode and second is None):
                        skip("missing texture")
                        continue
                else:
                    sprite = seq["shapes"][raw[228] if kind == 5 else raw[229]]
                    frames = len(sprite["regions"])
                    rect = sprite["regions"][0]
                    if frames == 2:
                        alternate = sprite["regions"][1]
                    quad = list(sprite["vertices"])
                    texture = sprite["texture"]
                life = particle_life(node)
                # Byte 32 fades the layer against the scene depth (PPU 0x5947c0): over 1 m
                # when 1, over the distance whose inverse per cm is at 40 otherwise.
                fade = 0.01 if raw[32] == 1 else struct.unpack_from(">f", raw, 40)[0]
                soft = round(1 / (100 * fade), 4) if raw[32] and fade > 0 else 0
                persistent = kind == 6 and tracks["looping"]
                try:
                    blend = blend_mode(tracks["blend"])
                except ValueError as error:
                    skip(str(error))
                    continue
                yield dict(effect=number, node=j, kind=kind, group=group, model=model, quad=quad,
                           texture=texture, soft=soft, second=second, uv_mode=uv_mode, frames=frames,
                           highlight=highlight, normal=normal, rect=rect, alternate=alternate,
                           position=origin["position"] if origin else [0, 0, 0],
                           rotation=origin["rotation"] if origin else [0, 0, 0],
                           binding=origin["binding"] if origin else 0,
                           joints=origin["joints"] if origin else [],
                           emitter=shape, parent=parent, keys=animation_keys(node),
                           count=timing["slots"] * (parent["burst"] if parent else 1),
                           duration=duration, life=life, period=timing["period"],
                           interval=timing["interval"], delay=timing["delay"],
                           stretch=node.get("stretch", False),
                           speed=motion[0][2], speed_range=motion[0][3],
                           blend=blend, priority=tracks["priority"], blend_bytes=tracks["blend"],
                           billboard=tracks["billboard"] if kind != 4 else 1, axes=tracks["axes"] & 7,
                           align=tracks["align"] if kind != 6 else 0,
                           loop=tracks["loop"], persistent=persistent, distort=distort, spawn=tracks["spawn"])


def basis(rotation):
    """Return the rows of Rz * Ry * Rx."""
    (sx, sy, sz), (cx, cy, cz) = [[f(a) for a in rotation] for f in (math.sin, math.cos)]
    return ((cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx),
            (sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx),
            (-sy, cy * sx, cy * cx))


def scale_axes(mode, scale):
    """Expand the emitter axis scale according to its mode (PPU 0x55ea14)."""
    a, b, c = scale
    return {0: (1, 1, 1), 1: (a, a, a), 2: (a, a, b), 3: (a, b, a), 4: (b, a, a), 5: (a, b, c)}.get(mode, (1, 1, 1))


def expand_axes(mode, values):
    """Apply a particle scale mode. Mode 0 leaves the three values unchanged."""
    return scale_axes(mode, values) if mode else tuple(values)


def emitter_parameters(shape, prefix=""):
    """Map an emitter to the uniforms that place a birth."""
    values = shape["values"] if shape else [0, 0, 1, 1, 1] + [0] * 8
    mode = shape["scale_mode"] if shape else 0
    return {
        f"{prefix}radius": vector([values[0] / 100, values[1] / 100]),
        f"{prefix}scale_axes": vector(scale_axes(mode, values[2:5])),
        f"{prefix}angle_offset": vector(values[5:7]),
        f"{prefix}angle_range": vector(values[7:9]),
    }


def vector(values):
    return f'Vector{len(values)}(' + ", ".join(f"{v:.8g}" for v in values) + ")"


def motion_parameters(item):
    """Map one layer to the uniforms of map_particles.gdshader."""
    shape = item["emitter"]
    params = dict(seed=item["effect"] * 256 + item["node"], row=item["row"], duration=item["duration"],
                  lifetime=item["life"], delay=round(item["delay"], 5),
                  **emitter_parameters(shape), **velocity_parameters(shape, item["speed"], item["speed_range"]))
    if item["streak"]:
        params["streak"] = "true"
    if item["persistent"]:
        params.update(persistent="true", loop_range=loop_range(item))
    if any(item.get("pivot", ())):
        params["pivot"] = vector(item["pivot"])
    parent = item["parent"]
    if parent:
        # Replay the births of the parent layer, which uses this seed.
        params.update(burst=parent["burst"], interval=round(item["interval"], 5),
                      parent_seed=item["effect"] * 256 + parent["seed_node"],
                      **emitter_parameters(parent["emitter"], "parent_"))
        if parent["at_death"]:
            params.update(at_death="true", parent_row=item["parent_row"], parent_duration=parent["duration"],
                          parent_lifetime=parent["life"],
                          **velocity_parameters(parent["emitter"], *parent["speed"], "parent_"))
    return params


def velocity_parameters(shape, speed, speed_range, prefix=""):
    values = shape["values"] if shape else [0] * 13
    return {
        f"{prefix}speed": vector([speed / 100, speed_range / 100]),
        f"{prefix}heading_offset": vector(values[9:11]),
        f"{prefix}heading_range": vector(values[11:13]),
        f"{prefix}direction_mode": shape["direction_mode"] if shape else 3,
    }


def loop_range(item):
    return vector([min(v, item["duration"]) for v in item["loop"]])


def shader_parameters(item):
    """Map one layer to the uniforms of map_vfx.gdshader."""
    pick = expand_axes(item["spawn"]["scale_mode"], (0, 1, 2))
    params = dict(
        region=vector(item["rect"]), alternate=vector(item["alternate"]), frames=item["frames"],
        row=item["row"], duration=item["duration"],
        billboard=item["billboard"], axes=item["axes"],
        scale_random=vector(item["spawn"]["scale"]), rotation_random=vector(item["spawn"]["rotation"]),
        scale_pick="Vector3i({}, {}, {})".format(*pick),
        flip=item["spawn"]["flip"], uv_flip=item["spawn"]["uv_flip"],
        scale_first=str(item["spawn"]["scale_first"]).lower(),
        is_mesh=str(item["kind"] == 6).lower(), morph=str(item["morph"]).lower())
    if item["kind"] == 4:
        params["points"] = "true"
    if item["streak"]:
        params["streak"] = "true"
    if item["stretch"]:
        params["stretchable"] = "true"
    if item["still"]:
        params.update(still="true", loop_range=loop_range(item),
                      seed=item["effect"] * 256 + item["node"])
        if any(item["pivot"]):
            params["pivot"] = vector(item["pivot"])
    if item["uv_mode"]:
        params["uv_mode"] = item["uv_mode"]
    if item["soft"]:
        params["soft_distance"] = item["soft"]
    return params


def is_still(item, one_shot):
    """Tell whether a layer is one looping mesh which stays on its node."""
    values = item["emitter"]["values"] if item["emitter"] else [0, 0]
    return (item["persistent"] and item["count"] == 1 and not one_shot and not any(values[:2])
            and not item["speed"] and not item["speed_range"] and not any(k[11] for k in item["keys"]))


def particle_properties(item, one_shot, fixed_seed):
    """Return the GPUParticles3D properties which replay the births of a layer."""
    period = item["period"]
    lines = [f'amount = {item["count"]}']
    if item["persistent"]:
        # The process shader loops these particles: Godot must not restart them.
        lines += ["lifetime = 3600.0", "explosiveness = 1.0"]
        if not one_shot:
            lines.append(f'preprocess = {item["loop"][1] / 30:.8g}')
    else:
        lines.append(f"lifetime = {period / 30:.8g}")
        if one_shot:
            births = item["count"] // (item["parent"]["burst"] if item["parent"] else 1) * item["interval"]
            lines.append(f"explosiveness = {max(0, 1 - births / period):.6g}")
        else:
            lines.append(f"preprocess = {period / 30:.8g}")
    if one_shot:
        lines += ["emitting = false", "one_shot = true"]
    if fixed_seed is not None:
        # Children replay the births of their parent from the same seed.
        lines += ["use_fixed_seed = true", f"seed = {fixed_seed}"]
    # Play at the frame rate: the shader interpolates the source ticks.
    return lines + ["fixed_fps = 0", "local_coords = false"]


def angle_samples(offset, width):
    """Return the angles where a trigonometric range can reach its extremes."""
    low, high = sorted((offset - width / 2, offset + width / 2))
    step = math.pi / 4
    return [low, high, *(i * step for i in range(math.ceil(low / step), math.floor(high / step) + 1))]


def spherical(pitch, yaw):
    return math.cos(pitch) * math.sin(yaw), -math.sin(pitch), math.cos(pitch) * math.cos(yaw)


def box(points):
    axes = list(zip(*points))
    return [min(a) for a in axes], [max(a) for a in axes]


def add_boxes(a, b):
    return [x + y for x, y in zip(a[0], b[0])], [x + y for x, y in zip(a[1], b[1])]


def spawn_points(shape):
    """Sample the birth positions of an emitter, in metres."""
    values = shape["values"] if shape else [0] * 13
    scale = scale_axes(shape["scale_mode"] if shape else 0, values[2:5])
    points = []
    for pitch in angle_samples(values[5], values[7]):
        for yaw in angle_samples(values[6], values[8]):
            outward = spherical(pitch, yaw)
            for radius in (values[0] / 100, (values[0] + values[1]) / 100):
                point = [o * radius * s for o, s in zip(outward, scale)]
                points.append((point, outward, (pitch, yaw)))
    return points


def headings(shape, births):
    """Sample the velocity directions of an emitter, as in the shader."""
    mode = shape["direction_mode"] if shape else 3
    if mode == 0:
        return [[v / math.hypot(*p) for v in p] if math.hypot(*p) > 0 else outward for p, outward, _ in births]
    if mode not in (1, 2):
        return [(0, 0, 1)]
    values = shape["values"]
    bases = [(0, 0)] if mode == 1 else {angles for *_, angles in births}
    return [spherical(pitch, yaw) for a, b in bases
            for pitch in angle_samples(a + values[9], values[11])
            for yaw in angle_samples(b + values[10], values[12])]


def geometry_box(item, keys, vertices):
    """Return the extent of one particle around its position, in node axes."""
    spawn = item["spawn"]
    extra = expand_axes(spawn["scale_mode"], (0, 1, 2))
    low, high = [], []
    for axis in range(3):
        grown = spawn["scale"][extra[axis]]
        low.append(min(k[4 + axis] for k in keys) + min(grown, 0))
        high.append(max(k[4 + axis] for k in keys) + max(grown, 0))
    largest = [max(abs(a), abs(b)) for a, b in zip(low, high)]
    if item["kind"] != 6:
        corners = [item["quad"][i:i + 3] for i in range(0, 12, 3)]
        radius = max(math.hypot(*c) for c in corners) / 100 * max(largest)
        return [-radius] * 3, [radius] * 3
    turns = any(spawn["rotation"]) or any(k[8 + i] for k in keys for i in range(3) if item["axes"] >> i & 1)
    if turns or item["billboard"] == 1:
        radius = max(math.hypot(*(v[i] * largest[i] for i in range(3))) for v in vertices) / 100
        return [-radius] * 3, [radius] * 3
    return box([v[i] * s[i] / 100 for i in range(3)] for v in vertices for s in (low, high))


def bounds(item, keys, vertices=()):
    """Return the box swept by a layer, in the axes of its node and in metres."""
    births = spawn_points(item["emitter"])
    result = box(p for p, *_ in births)
    travel = [k[7] for k in keys]
    speeds = item["speed"] / 100, (item["speed"] + item["speed_range"]) / 100
    reach = [t * v for t in (min(travel), max(travel)) for v in speeds]
    result = add_boxes(result, box([v * r for v in d] for d in headings(item["emitter"], births) for r in reach))
    if item["parent"]:
        parent = item["parent"]
        starts = spawn_points(parent["emitter"])
        result = add_boxes(result, box(p for p, *_ in starts))
        if parent["at_death"]:
            last = parent["keys"][-1]
            speed, spread = parent["speed"]
            ends = [last[7] * v / 100 for v in (speed, speed + spread)]
            result = add_boxes(result, box([v * r for v in d] for d in headings(parent["emitter"], starts) for r in ends))
            result = add_boxes(result, box([u * last[11] for u in basis(item["rotation"])[1]] for _ in range(1)))
    # Gravity follows the world Y axis, which is the second row of the node basis.
    up = basis(item["rotation"])[1]
    result = add_boxes(result, box([u * k[11] for u in up] for k in keys))
    result = add_boxes(result, geometry_box(item, keys, vertices))
    margin = 0.05
    return [v - margin for v in result[0]], [v + margin for v in result[1]]


def place(item, keys, models, morph_pairs):
    """Set the node transform, pivot and box of a layer."""
    rows = basis(item["rotation"])
    vertices = []
    if item["kind"] == 6:
        key = str(item["model"])
        vertices = list(models[key]["vertices"])
        if key in morph_pairs:
            vertices += models[str(morph_pairs[key])]["vertices"]
    low, high = bounds(item, keys, vertices)
    pivot = [0, 0, 0]
    # Some meshes are authored far from their node: move the origin onto them.
    if item["kind"] == 6 and not all(a <= 0 <= b for a, b in zip(low, high)):
        pivot = [round((a + b) / 2, 4) for a, b in zip(low, high)]
    origin = [p / 100 + sum(v * c for v, c in zip(row, pivot)) for p, row in zip(item["position"], rows)]
    item.update(rows=rows, pivot=pivot, origin=origin,
                low=[a - p for a, p in zip(low, pivot)], high=[b - p for b, p in zip(high, pivot)])


def effect_center(items):
    """Return the middle of the layers of one sequence."""
    points = []
    for item in items:
        for corner in range(8):
            local = [item["high" if corner >> i & 1 else "low"][i] for i in range(3)]
            points.append([o + sum(r * v for r, v in zip(row, local))
                           for o, row in zip(item["origin"], item["rows"])])
    low, high = box(points)
    return [round((a + b) / 2, 4) for a, b in zip(low, high)]


def share_boxes(items):
    """Give the box of the whole family to each parent and its children.

    Godot pauses the particles outside of the view: a family has to stop together, or
    the children would no longer meet their parent.
    """
    families = {}
    for item in items:
        node = item["parent"]["seed_node"] if item["parent"] else item["node"]
        families.setdefault((item["effect"], node), []).append(item)
    for family in families.values():
        if len(family) == 1:
            continue
        points = []
        for item in family:
            for corner in range(8):
                local = [item["high" if corner >> i & 1 else "low"][i] for i in range(3)]
                points.append([o + sum(r * v for r, v in zip(row, local))
                               for o, row in zip(item["origin"], item["rows"])])
        for item in family:
            # The rows are orthonormal: their transpose brings the points back.
            item["low"], item["high"] = box(
                [sum(item["rows"][r][c] * (p[r] - item["origin"][r]) for r in range(3)) for c in range(3)]
                for p in points)


def player_scene(items, resource_path):
    """Build the scene of the point sprites, to be attached to the player.

    The console keeps these sequences in front of its camera. Here they are born around
    the player and then stay in world space.
    """
    header = ["[gd_scene format=3]",
              f'[ext_resource type="Shader" path="{resource_path}particles.gdshader" id="points"]',
              f'[ext_resource type="Shader" path="{resource_path}mix.gdshader" id="mix"]',
              f'[ext_resource type="Texture2D" path="{resource_path}tracks.res" id="tracks"]']
    body = ['[node name="PlayerEffects" type="Node3D"]']
    resources, used = [], set()
    for item in items:
        name = f'Effect{item["effect"]}Layer{item["node"]}'
        texture, mesh = f'texture_{item["texture"]}', item["mesh"]
        for key, kind in ((texture, "Texture2D"), (mesh, "ArrayMesh")):
            if key not in used:
                used.add(key)
                header.append(f'[ext_resource type="{kind}" path="{resource_path}{key}.res" id="{key}"]')
        look = ("row", "duration", "region", "alternate", "frames", "points")
        looks = {k: v for k, v in shader_parameters(item).items() if k in look}
        for material, shader, params, extra in (
                ("process", "points", motion_parameters(item), ["shader_parameter/centred = true"]),
                ("draw", "mix", looks, [f'shader_parameter/atlas = ExtResource("{texture}")']),
        ):
            resources.extend([f'[sub_resource type="ShaderMaterial" id="{material}_{name}"]',
                              f'shader = ExtResource("{shader}")',
                              *([f'render_priority = {item["priority"]}'] if material == "draw" else []),
                              'shader_parameter/tracks = ExtResource("tracks")', *extra,
                              *(f"shader_parameter/{k} = {v}" for k, v in params.items())])
        body.extend([f'[node name="{name}" type="GPUParticles3D" parent="."]',
                     # The height the third person camera aims at.
                     'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 1.3, 0)',
                     'cast_shadow = 0',
                     *particle_properties(item, False, None),
                     # Particles stay behind a moving player for one lifetime.
                     'visibility_aabb = AABB(-12, -12, -12, 24, 24, 24)',
                     f'metadata/sqb_blend = {vector(item["blend_bytes"])}',
                     f'material_override = SubResource("draw_{name}")',
                     f'process_material = SubResource("process_{name}")',
                     f'draw_pass_1 = ExtResource("{mesh}")'])
    return "\n".join(header + resources + body) + "\n"


def convert(source, stage, godot):
    payload = json.loads((source / "source.json").read_text())
    destination = Path(payload["target"])
    target = stage / destination
    target.mkdir(parents=True, exist_ok=True)
    (stage / "project.godot").write_text("config_version=5\n")
    skipped = []
    items = list(layers(payload, skipped))
    textures = {item[key] for item in items for key in ("texture", "second", "highlight", "normal")}
    one_shot = payload["one_shot"]
    rows, textures, quads = [], sorted(textures - {None}), []

    def row_index(keys):
        if keys not in rows:
            rows.append(keys)
        return rows.index(keys)

    for item in items:
        item["still"] = is_still(item, one_shot)
        # Only camera facing sprites follow their velocity.
        item["streak"] = item["kind"] == 5 and bool(item["align"]) and item["billboard"] != 0
        item["row"] = row_index(item.pop("keys"))
        if item["parent"] and item["parent"]["at_death"]:
            item["parent_row"] = row_index(item["parent"]["keys"])
        item["morph"] = str(item["model"]) in payload["morph_pairs"]
        if item["quad"] is not None:
            if item["quad"] not in quads:
                quads.append(item["quad"])
            item["mesh"] = f"quad_{quads.index(item['quad'])}"
        else:
            item["mesh"] = f"mesh_{item['model']}"
    # Godot Image.set_pixel truncates when writing RGBAH. Round to nearest first.
    half = struct.Struct(">20e")
    for row in rows:
        for key in row:
            key[4:] = half.unpack(half.pack(*key[4:]))
    models = sorted({item["model"] for item in items} - {0})
    job = dict(rows=rows, textures=textures, quads=quads, models=payload["models"],
               used_models=list(map(str, models)), morph_pairs=payload["morph_pairs"],
               destination=f"res://{destination.as_posix()}/",
               width=max(map(len, rows)), source=str(source.resolve()))
    (stage / "job.json").write_text(json.dumps(job, allow_nan=False))
    subprocess.run([godot, "--headless", "--path", stage, "--log-file", stage / "bake.log", "--script", HERE / "bake_map_vfx.gd"],
                   check=True, timeout=90)
    # The console carries the point sprites of a map in front of its camera.
    carried = [item for item in items if item["kind"] == 4 and not one_shot]
    if any(item["blend"] != "mix" or item["soft"] or item["parent"] for item in carried):
        raise ValueError("Unsupported point sprite layer")
    for item in items:
        if item["kind"] != 4 or one_shot:
            place(item, rows[item["row"]], payload["models"], payload["morph_pairs"])
    placed = [item for item in items if item["kind"] != 4 or one_shot]
    share_boxes(placed)
    # Scripts place one-shot sequences: keep their nodes on the source origin.
    centers = {effect: [0, 0, 0] if payload["one_shot"] else effect_center([i for i in placed if i["effect"] == effect])
               for effect in {i["effect"] for i in placed}}
    header = ["[gd_scene format=3]"]
    body = ['[node name="MapEffects" type="Node3D"]']
    resources = []

    def external(name, kind, extension="res"):
        filename = f"{name}.{extension}"
        if not (target / filename).is_file():
            raise ValueError(f"Missing resource {filename}")
        header.append(f'[ext_resource type="{kind}" path="res://{destination.as_posix()}/{filename}" id="{name}"]')

    shader = (HERE.parents[1] / "godot/utility/map_vfx.gdshader").read_text()
    # Alpha blended matter receives the scene lighting. A sequence with additive glows is a
    # light source (fire), so all of its layers stay emissive, like the point sprites.
    glowing = {item["effect"] for item in items if item["blend"] == "add"}
    for item in items:
        item["lit"] = (item["blend"] == "mix" and item["kind"] != 4 and item["effect"] not in glowing
                       and not item["distort"])
        item["shader"] = "distort" if item["distort"] else "lit" if item["lit"] else item["blend"]
        # Only lit meshes can show the highlights of the console.
        if item["lit"] and (item["highlight"] is not None or item["normal"] is not None):
            item["shader"] = "gloss"
        # Only soft layers read the depth buffer.
        if item["soft"]:
            item["shader"] += "_soft"
    for name in sorted({item["shader"] for item in items}):
        output, (name, _, soft) = name, name.partition("_")
        code = shader.replace("blend_mix", "blend_add" if name == "add" else "blend_mix")
        if name == "add":
            code = code.replace("const bool ADDITIVE = false;", "const bool ADDITIVE = true;")
            # Fog would tint the whole quad of an additive sprite, not only its light.
            code = code.replace("unshaded, ", "unshaded, fog_disabled, ")
        if name == "distort":
            # The copied screen already contains the fog.
            code = code.replace("unshaded, ", "unshaded, fog_disabled, ")
            code = code.replace("shader_type spatial;\n", "shader_type spatial;\n#define DISTORT\n")
        if name == "lit":
            code = code.replace("unshaded, ", "specular_disabled, ").replace("shadows_disabled, ", "")
        if name == "gloss":
            code = code.replace("unshaded, ", "").replace("shadows_disabled, ", "")
            code = code.replace("shader_type spatial;\n", "shader_type spatial;\n#define GLOSS\n")
        if soft:
            code = code.replace("shader_type spatial;\n", "shader_type spatial;\n#define SOFT\n")
        (target / f"{output}.gdshader").write_text(code)
        external(output, "Shader", "gdshader")
    if any(not item["still"] for item in items):
        code = (HERE.parents[1] / "godot/utility/map_particles.gdshader").read_text()
        (target / "particles.gdshader").write_text(code)
        external("particles", "Shader", "gdshader")
    external("tracks", "Texture2D")
    for key in textures:
        external(f"texture_{key}", "Texture2D")
    for name in sorted({item["mesh"] for item in items}):
        external(name, "ArrayMesh")
    materials = {}
    families = {(item["effect"], node) for item in items if item["parent"]
                for node in (item["node"], item["parent"]["seed_node"])}
    seen = set()
    for group in payload["groups"]:
        for effect in group["effects"]:
            if effect in seen:
                raise ValueError(f"Repeated placement of effect {effect} requires a placement adapter")
            seen.add(effect)
            if any(item["effect"] == effect for item in carried) and effect not in centers:
                continue
            center = ", ".join(f"{v:.8g}" for v in centers.get(effect, [0, 0, 0]))
            body.extend([f'[node name="Effect{effect}" type="Node3D" parent="."]',
                         f'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {center})',
                         f'metadata/center_cm = {vector(group["center"])}',
                         f'metadata/extent_cm = {vector(group["extent"])}'])
    for item in placed:
        effect, count = item["effect"], item["count"]
        params = dict(atlas=f'ExtResource("texture_{item["texture"]}")', tracks='ExtResource("tracks")',
                      **shader_parameters(item))
        if item["second"] is not None:
            # Offsets are read as raw values, blended colours as sRGB.
            sampler = "warp" if item["uv_mode"] == 3 else "atlas2"
            params[sampler] = f'ExtResource("texture_{item["second"]}")'
        if item["shader"].startswith("gloss"):
            for key, uniform in (("highlight", "highlight_ramp"), ("normal", "normal_map")):
                if item[key] is not None:
                    params[uniform] = f'ExtResource("texture_{item[key]}")'
                    params[f"has_{key}"] = "true"
        signature = (item["shader"], item["priority"], *params.values())
        if signature not in materials:
            name = f"material_{len(materials)}"
            materials[signature] = name
            resources.extend([f'[sub_resource type="ShaderMaterial" id="{name}"]',
                              f'shader = ExtResource("{item["shader"]}")',
                              # The SQB draw pass orders the layers of one sequence (PPU 0x5785f8).
                              # Godot copies the screen before transparent objects: draw the
                              # offset first so that it does not hide the flame behind it.
                              f'render_priority = {-1 if item["distort"] else item["priority"]}'])
            resources.extend(f"shader_parameter/{k} = {v}" for k, v in params.items())
        origin = [v - c for v, c in zip(item["origin"], centers[effect])]
        flat = [v for r in item["rows"] for v in r] + origin
        size = [b - a for a, b in zip(item["low"], item["high"])]
        # The editor and the culling both read this box, in the axes of the node.
        swept = f'AABB({", ".join(f"{v:.6g}" for v in item["low"] + size)})'
        if item["still"]:
            kind, details = "MeshInstance3D", [f"custom_aabb = {swept}", f'mesh = ExtResource("{item["mesh"]}")']
        else:
            kind = "GPUParticles3D"
            process = f'process_{effect}_{item["node"]}'
            resources.extend([f'[sub_resource type="ShaderMaterial" id="{process}"]',
                              'shader = ExtResource("particles")', 'shader_parameter/tracks = ExtResource("tracks")',
                              *(f"shader_parameter/{k} = {v}" for k, v in motion_parameters(item).items())])
            seed = effect if (effect, item["node"]) in families else None
            details = [*particle_properties(item, one_shot, seed), f"visibility_aabb = {swept}",
                       f'process_material = SubResource("{process}")', f'draw_pass_1 = ExtResource("{item["mesh"]}")']
        body.extend([f'[node name="Layer{item["node"]}" type="{kind}" parent="Effect{effect}"]',
                     'transform = Transform3D(' + ", ".join(f"{v:.8g}" for v in flat) + ")",
                     'cast_shadow = 0',
                     # Moving particles sample the light probes instead of a lightmap.
                     *(['gi_mode = 2'] if item["lit"] else []),
                     f'metadata/sqb_blend = {vector(item["blend_bytes"])}',
                     # Joints which carry or stretch the layer, for the sequences of characters.
                     *([f'metadata/sqb_joints = PackedInt32Array({", ".join(map(str, item["joints"]))})',
                        f'metadata/sqb_binding = {item["binding"]}'] if one_shot and item["binding"] in (2, 4, 6) else []),
                     f'material_override = SubResource("{materials[signature]}")', *details])
    if carried:
        scene = player_scene(carried, f"res://{destination.as_posix()}/")
        (target / "player_effects.tscn").write_text(scene)
    if payload["water"]:
        points = [point for triangle in payload["water"] for point in triangle]
        low, high = box(points)
        middle = [(a + b) / 2 for a, b in zip(low, high)]
        # Reach the floor of the pool and the feet standing above the surface.
        size = [high[0] - low[0], high[1] - low[1] + 3, high[2] - low[2]]
        script = "res://majin_utility/majin_water_area.gd"
        header.extend([f'[ext_resource type="Script" path="{script}" id="water_script"]',
                       f'[ext_resource type="PackedScene" path="res://{destination.as_posix()}/water_splash/effects.tscn"'
                       ' id="water_splash"]'])
        resources.extend(['[sub_resource type="BoxShape3D" id="water_shape"]', f'size = {vector(size)}'])
        flat = ", ".join(f"{v:.8g}" for point in points for v in point)
        body.extend(['[node name="Water" type="Area3D" parent="."]',
                     'collision_layer = 0', 'collision_mask = 4294967295', 'monitorable = false',
                     'script = ExtResource("water_script")',
                     f'triangles = PackedVector3Array({flat})',
                     'splashes = ExtResource("water_splash")',
                     '[node name="Shape" type="CollisionShape3D" parent="Water"]',
                     f'transform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {", ".join(f"{v:.8g}" for v in middle)})',
                     'shape = SubResource("water_shape")'])
    (target / "effects.tscn").write_text("\n".join(header + resources + body) + "\n")
    (source / "skipped.json").write_text(json.dumps(skipped, indent=2) + "\n")
    for item in skipped:
        print("Skipped effect {effect} node {node}: {reason}".format(**item))


def integrate_scene(scene, profile, parent, filename="effects.tscn", name="MapEffects", key="map_vfx"):
    """Attach a generated instance to an existing direct child of the scene root."""
    if not re.fullmatch(r"[\w -]+", parent):
        raise ValueError("Expected a direct child name")
    path = f"res://{profile.target.as_posix()}/{filename}"
    reference = f'[ext_resource type="PackedScene" path="{path}" id="{key}"]'
    instance = f'[node name="{name}" parent="{parent}" instance=ExtResource("{key}")]'
    existing = re.search(r'^\[ext_resource [^\n]*path="' + re.escape(path) + r'"[^\n]*id="([^"]+)"', scene, re.M)
    if existing and re.search(r'^\[node name="' + name + r'" parent="' + re.escape(parent) +
                              r'"[^\n]*instance=ExtResource\("' + re.escape(existing[1]) + r'"\)', scene, re.M):
        return scene
    anchor = re.search(r'^\[node name="' + re.escape(parent) + r'"[^\n]*parent="\."', scene, re.M)
    if not anchor or existing or f'id="{key}"' in scene or f'name="{name}" parent="{parent}"' in scene:
        raise ValueError(f"Missing parent or conflicting VFX instance under {parent}")
    resource = re.search(r'^\[(?:ext_resource|sub_resource|node) ', scene, re.M)
    # Preserve the order of existing scene instances such as the map GLB.
    child = re.search(r'^\[node [^\n]*parent="' + re.escape(parent) + r'"(?![^\n]* instance=)', scene, re.M)
    end = re.search(r'^\[(?:connection|editable) ', scene, re.M)
    pos = child.start() if child else end.start() if end else len(scene)
    return (scene[:resource.start()] + reference + "\n" + scene[resource.start():pos].rstrip()
            + "\n\n" + instance + "\n\n" + scene[pos:]).rstrip() + "\n"


def run(profile, root, out, godot, project=None, scene_path=None, parent=None, prepare=None):
    extract(root, out, profile)
    splash_out = None
    if json.loads((out / "source.json").read_text())["water"]:
        archive = root / "package/PS3_GAME/USRDIR/finalizedPS3/KB/package/static.pak"
        table = next(data for name, _, data in indexed_resources(archive.read_bytes())
                     if name == "KB/effect/footEffect")
        splash_out = out / "water_splash"
        extract(root, splash_out, SplashProfile(profile.number, profile.target / "water_splash"),
                [foot_effects(table, **WATER_STEP)])
    if project is None:
        return
    if scene_path:
        path = project / scene_path
        if not path.resolve().is_relative_to(project.resolve()) or path.suffix != ".tscn":
            raise ValueError("Expected a project-relative .tscn path")
        original = path.read_text()
        updated = integrate_scene(prepare(original) if prepare else original, profile, parent)
    with tempfile.TemporaryDirectory() as folder:
        stage = Path(folder)
        if splash_out:
            convert(splash_out, stage, godot)
        convert(out, stage, godot)
        installed = project / profile.target
        built = stage / profile.target
        if scene_path and (built / "player_effects.tscn").is_file():
            updated = integrate_scene(updated, profile, "Player", "player_effects.tscn",
                                      "PlayerEffects", "map_player_vfx")
        if splash_out:
            utility = project / "majin_utility"
            utility.mkdir(exist_ok=True)
            shutil.copy(HERE.parents[1] / "godot/utility/majin_water_area.gd", utility)
        for old in installed.rglob("*") if installed.is_dir() else []:
            # Godot owns the .uid sidecars of the files that are still generated.
            if old.suffix in (".res", ".gdshader", ".tscn") and not (built / old.relative_to(installed)).exists():
                old.unlink()
                old.with_name(old.name + ".uid").unlink(missing_ok=True)
        shutil.copytree(built, installed, dirs_exist_ok=True)
    if scene_path and original != updated:
        path.write_text(updated)


def main(default=None):
    parser = argparse.ArgumentParser(description=__doc__)
    if default is None:
        parser.add_argument("--map", type=int, required=True)
    parser.add_argument("--root", type=Path, default=Path("game_files"))
    parser.add_argument("--out", type=Path)
    parser.add_argument("--godot", default="godot")
    parser.add_argument("--project", type=Path)
    parser.add_argument("--scene", type=Path, help="Project-relative scene to update")
    parser.add_argument("--parent", help="Direct child containing the map")
    parser.add_argument("--resources-only", action="store_true")
    args = parser.parse_args()
    if bool(args.scene) != bool(args.parent) or (args.scene and (not args.project or args.resources_only)):
        parser.error("--scene and --parent require each other and --project")
    number = default if default is not None else args.map
    profile = MapProfile(number)
    prepare = None
    if number == 513:
        from .map513_vfx import CASTLE, remove_placeholders
        profile = CASTLE
        if not args.resources_only and not args.scene:
            args.scene, args.parent = Path("levels/castle_opening/castle_opening.tscn"), "Map513"
        if args.scene == Path("levels/castle_opening/castle_opening.tscn") and args.parent == "Map513":
            prepare = remove_placeholders
    run(profile, args.root, args.out or Path(f"output/{profile.name}-vfx"), args.godot,
        args.project, args.scene, args.parent, prepare)


if __name__ == "__main__":
    main()
