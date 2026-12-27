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
# Common bank normal maps drawn by the original screen distortion pass.
DISTORTION_TEXTURES = {1008}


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


def extract(root, out, profile):
    kb = root / "decompressed/KB"
    source = root / "package/PS3_GAME/USRDIR/finalizedPS3/KB/vfx"
    groups = placements((kb / f"data/map/map{profile.number:04d}/effect").read_bytes())
    ids = {i for group in groups for i in group["effects"]}
    textures, meshes, effects = {}, {}, {}
    for name in (*profile.shared_banks, profile.name):
        if name == profile.name:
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
                    node.update(model=model, screen=screen,
                                texture=None if screen else texture_slots[str(raw[238])])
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
               "morph_pairs": profile.morph_pairs}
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
    """Read the position and Euler rotation (radians) of a type 1 node."""
    values = struct.unpack_from(">10f", raw, 44)
    return {"position": list(values[4:7]), "rotation": list(values[7:10])}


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
    """Bake five RGBA texels per tick. Lengths are in metres."""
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
        uv = value[7:11] if kind == 6 else [0] * 4
        morph = value[19] if kind == 6 else 0
        # Gravity adds (channel 0 * elapsed ticks) to the offset on each tick.
        fall += dynamics[0] * tick
        keys.append([*appearance[0], x, y, z, travel, *rotation, fall / 100, *uv, morph, 0, 0, 0])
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


def birth_burst(nodes, node, parent):
    """Describe a child emitted once when its parent particle is born, or None.

    The child inherits the parent position, which is its spawn point at that time.
    Byte 65 set to 1 ties the emission to the death of the parent (PPU 0x560564).
    Children emitted over the parent life are not converted either.
    """
    carrier = nodes[parent]
    tracks = node["tracks"]
    if carrier["type"] != 5 or tracks["emission"] == 1:
        return None
    shape, origin, grandparent = ancestry(nodes, carrier)
    rate = emission_rate(carrier["tracks"]["motion"])
    lives_on = 2 * tracks["duration"] >= carrier["tracks"]["duration"]
    at_birth = emission_rate(tracks["motion"]) >= tracks["count"] > 0
    if grandparent is not None or rate <= 0 or not (at_birth and lives_on):
        return None
    life = carrier["tracks"]["duration"] + carrier["tracks"]["life_extra"]
    amount = min(carrier["tracks"]["count"], math.ceil(rate * life))
    if not amount:
        return None
    return dict(seed_node=parent, amount=amount, period=max(life, amount / rate),
                emitter=shape, origin=origin, burst=tracks["count"])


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
                rate = emission_rate(motion)
                duration, count = tracks["duration"], tracks["count"]
                if rate <= 0 or not count or not duration:
                    skip("never emits")
                    continue
                parent = None
                if carrier is not None:
                    parent = birth_burst(nodes, node, carrier)
                    if parent is None:
                        skip("emitted over the life or at the death of another particle")
                        continue
                    origin = parent["origin"]
                model, quad, frames = 0, None, 1
                rect = alternate = [0, 0, 1, 1]
                if kind == 6:
                    model = node["model"]
                    texture = node["texture"]
                    if node["screen"] or texture in DISTORTION_TEXTURES:
                        skip("screen distortion pass")
                        continue
                else:
                    sprite = seq["shapes"][raw[228] if kind == 5 else raw[229]]
                    frames = len(sprite["regions"])
                    rect = sprite["regions"][0]
                    if frames == 2:
                        alternate = sprite["regions"][1]
                    quad = list(sprite["vertices"])
                    texture = sprite["texture"]
                life = duration + tracks["life_extra"]
                persistent = kind == 6 and tracks["looping"]
                # Immortal particles accumulate until the node limit.
                amount = count if persistent else min(count, math.ceil(rate * life))
                period = max(life, amount / rate)
                if parent:
                    amount, period = parent["amount"], parent["period"]
                try:
                    blend = blend_mode(tracks["blend"])
                except ValueError as error:
                    skip(str(error))
                    continue
                yield dict(effect=number, node=j, kind=kind, group=group, model=model, quad=quad,
                           texture=texture, frames=frames, rect=rect, alternate=alternate,
                           position=origin["position"] if origin else [0, 0, 0],
                           rotation=origin["rotation"] if origin else [0, 0, 0],
                           emitter=shape, parent=parent, keys=animation_keys(node),
                           count=amount * (parent["burst"] if parent else 1), slots=amount,
                           duration=duration, life=life, period=period,
                           speed=motion[0][2], speed_range=motion[0][3],
                           blend=blend, priority=tracks["priority"], blend_bytes=tracks["blend"],
                           billboard=tracks["billboard"] if kind != 4 else 1, axes=tracks["axes"] & 7,
                           align=tracks["align"] if kind != 6 else 0,
                           loop=tracks["loop"], persistent=persistent, spawn=tracks["spawn"])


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


def shader_parameters(item):
    """Map one layer to the uniforms of map_vfx.gdshader."""
    values = item["emitter"]["values"] if item["emitter"] else [0] * 13
    pick = expand_axes(item["spawn"]["scale_mode"], (0, 1, 2))
    params = dict(
        region=vector(item["rect"]), alternate=vector(item["alternate"]), frames=item["frames"],
        row=item["row"], duration=item["duration"], lifetime=item["life"], period=item["period"],
        amount=item["slots"], speed=vector([item["speed"] / 100, item["speed_range"] / 100]),
        **emitter_parameters(item["emitter"]),
        heading_offset=vector(values[9:11]), heading_range=vector(values[11:13]),
        direction_mode=item["emitter"]["direction_mode"] if item["emitter"] else 3,
        billboard=item["billboard"], align=item["align"], axes=item["axes"],
        scale_random=vector(item["spawn"]["scale"]), rotation_random=vector(item["spawn"]["rotation"]),
        scale_pick="Vector3i({}, {}, {})".format(*pick),
        flip=item["spawn"]["flip"], uv_flip=item["spawn"]["uv_flip"],
        scale_first=str(item["spawn"]["scale_first"]).lower(),
        is_mesh=str(item["kind"] == 6).lower(), morph=str(item["morph"]).lower(),
        sky=str(item["kind"] == 4).lower(), persistent=str(item["persistent"]).lower(),
        loop_range=vector([min(v, item["duration"]) for v in item["loop"]]))
    if item["parent"]:
        # Replay the births of the parent layer, which uses this seed.
        params.update(burst=item["parent"]["burst"],
                      parent_seed=item["effect"] * 256 + item["parent"]["seed_node"],
                      **emitter_parameters(item["parent"]["emitter"], "parent_"))
    return params


def emitter_reach(shape):
    values = shape["values"] if shape else [0] * 13
    mode = shape["scale_mode"] if shape else 0
    return (values[0] + values[1]) / 100 * max(1, *map(abs, scale_axes(mode, values[2:5])))


def bounds(item, keys):
    """Return a conservative half extent in metres around the emitter."""
    reach = emitter_reach(item["emitter"])
    if item["parent"]:
        reach += emitter_reach(item["parent"]["emitter"])
    travel = max(abs(k[7]) for k in keys) * (abs(item["speed"]) + abs(item["speed_range"])) / 100
    fall = max(abs(k[11]) for k in keys)
    size = max(map(abs, item["quad"])) / 100 if item["quad"] else 8
    scale = max(abs(v) for k in keys for v in k[4:7]) + max(map(abs, item["spawn"]["scale"]))
    return reach + travel + fall + size * scale * 1.5


def convert(source, stage, godot):
    payload = json.loads((source / "source.json").read_text())
    destination = MapProfile(int(payload["map"])).target
    target = stage / destination
    target.mkdir(parents=True, exist_ok=True)
    (stage / "project.godot").write_text("config_version=5\n")
    skipped = []
    items = list(layers(payload, skipped))
    rows, textures, quads = [], sorted({item["texture"] for item in items}), []
    for item in items:
        keys = item.pop("keys")
        if keys not in rows:
            rows.append(keys)
        item["row"] = rows.index(keys)
        item["morph"] = str(item["model"]) in payload["morph_pairs"]
        if item["quad"] is not None:
            if item["quad"] not in quads:
                quads.append(item["quad"])
            item["mesh"] = f"quad_{quads.index(item['quad'])}"
        else:
            item["mesh"] = f"mesh_{item['model']}"
    # Godot Image.set_pixel truncates when writing RGBAH. Round to nearest first.
    half = struct.Struct(">16e")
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
    # light source (fire), so all of its layers stay emissive, like the sky.
    glowing = {item["effect"] for item in items if item["blend"] == "add"}
    for item in items:
        item["lit"] = item["blend"] == "mix" and item["kind"] != 4 and item["effect"] not in glowing
        item["shader"] = "lit" if item["lit"] else item["blend"]
    for name in sorted({item["shader"] for item in items}):
        code = shader.replace("blend_mix", "blend_add" if name == "add" else "blend_mix")
        if name == "add":
            code = code.replace("const bool ADDITIVE = false;", "const bool ADDITIVE = true;")
            # Fog would tint the whole quad of an additive sprite, not only its light.
            code = code.replace("unshaded, ", "unshaded, fog_disabled, ")
        if name == "lit":
            code = code.replace("unshaded, ", "specular_disabled, ").replace("shadows_disabled, ", "")
        (target / f"{name}.gdshader").write_text(code)
        external(name, "Shader", "gdshader")
    external("tracks", "Texture2D")
    for key in textures:
        external(f"texture_{key}", "Texture2D")
    for name in sorted({item["mesh"] for item in items}):
        external(name, "ArrayMesh")
    materials, batches = {}, set()
    seen = set()
    for group in payload["groups"]:
        for effect in group["effects"]:
            if effect in seen:
                raise ValueError(f"Repeated placement of effect {effect} requires a placement adapter")
            seen.add(effect)
            body.extend([f'[node name="Effect{effect}" type="Node3D" parent="."]',
                         f'metadata/center_cm = {vector(group["center"])}',
                         f'metadata/extent_cm = {vector(group["extent"])}'])
    for item in items:
        effect, count = item["effect"], item["count"]
        params = dict(atlas=f'ExtResource("texture_{item["texture"]}")', tracks='ExtResource("tracks")',
                      seed=effect * 256 + item["node"], **shader_parameters(item))
        signature = (item["shader"], item["priority"], *params.values())
        if signature not in materials:
            name = f"material_{len(materials)}"
            materials[signature] = name
            resources.extend([f'[sub_resource type="ShaderMaterial" id="{name}"]',
                              f'shader = ExtResource("{item["shader"]}")',
                              # The SQB draw pass orders the layers of one sequence (PPU 0x5785f8).
                              f'render_priority = {item["priority"]}'])
            resources.extend(f"shader_parameter/{k} = {v}" for k, v in params.items())
        batch = f"batch_{item['mesh']}_{count}"
        if batch not in batches:
            batches.add(batch)
            buffer = ", ".join(["1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0"] * count)
            resources.extend([f'[sub_resource type="MultiMesh" id="{batch}"]',
                              'transform_format = 1', f'mesh = ExtResource("{item["mesh"]}")',
                              f'instance_count = {count}', f'buffer = PackedFloat32Array({buffer})'])
        origin = [v / 100 for v in item["position"]]
        rows_ = basis(item["rotation"])
        extent = bounds(item, rows[item["row"]])
        if item["kind"] == 4:
            extent = sum(v ** 2 for v in item["group"]["extent"]) ** 0.5 / 100
            origin = [v / 100 for v in item["group"]["center"]]
        flat = [v for r in rows_ for v in r] + origin
        body.extend([f'[node name="Layer{item["node"]}" type="MultiMeshInstance3D" parent="Effect{effect}"]',
                     'transform = Transform3D(' + ", ".join(f"{v:.8g}" for v in flat) + ")",
                     'cast_shadow = 0',
                     # Moving particles sample the light probes instead of a lightmap.
                     *(['gi_mode = 2'] if item["lit"] else []),
                     f'custom_aabb = AABB({-extent:.6g}, {-extent:.6g}, {-extent:.6g}, '
                     f'{2 * extent:.6g}, {2 * extent:.6g}, {2 * extent:.6g})',
                     f'metadata/sqb_blend = {vector(item["blend_bytes"])}',
                     f'material_override = SubResource("{materials[signature]}")',
                     f'multimesh = SubResource("{batch}")'])
    (target / "effects.tscn").write_text("\n".join(header + resources + body) + "\n")
    (source / "skipped.json").write_text(json.dumps(skipped, indent=2) + "\n")
    for item in skipped:
        print("Skipped effect {effect} node {node}: {reason}".format(**item))


def integrate_scene(scene, profile, parent):
    """Attach the generated instance to an existing direct child of the scene root."""
    if not re.fullmatch(r"[\w -]+", parent):
        raise ValueError("Expected a direct child name")
    path = f"res://{profile.target.as_posix()}/effects.tscn"
    reference = f'[ext_resource type="PackedScene" path="{path}" id="map_vfx"]'
    instance = f'[node name="MapEffects" parent="{parent}" instance=ExtResource("map_vfx")]'
    existing = re.search(r'^\[ext_resource [^\n]*path="' + re.escape(path) + r'"[^\n]*id="([^"]+)"', scene, re.M)
    if existing and re.search(r'^\[node name="MapEffects" parent="' + re.escape(parent) +
                              r'"[^\n]*instance=ExtResource\("' + re.escape(existing[1]) + r'"\)', scene, re.M):
        return scene
    anchor = re.search(r'^\[node name="' + re.escape(parent) + r'"[^\n]*parent="\."', scene, re.M)
    if not anchor or existing or 'id="map_vfx"' in scene or f'name="MapEffects" parent="{parent}"' in scene:
        raise ValueError(f"Missing parent or conflicting VFX instance under {parent}")
    resource = re.search(r'^\[(?:ext_resource|sub_resource|node) ', scene, re.M)
    # Preserve the order of existing scene instances such as the map GLB.
    child = re.search(r'^\[node [^\n]*parent="' + re.escape(parent) + r'"(?![^\n]* instance=)', scene, re.M)
    end = re.search(r'^\[(?:connection|editable) ', scene, re.M)
    pos = child.start() if child else end.start() if end else len(scene)
    return (scene[:resource.start()] + reference + "\n" + scene[resource.start():pos].rstrip()
            + "\n\n" + instance + "\n\n" + scene[pos:])


def run(profile, root, out, godot, project=None, scene_path=None, parent=None, prepare=None):
    extract(root, out, profile)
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
        convert(out, stage, godot)
        installed = project / profile.target
        built = stage / profile.target
        for old in installed.glob("*") if installed.is_dir() else []:
            # Godot owns the .uid sidecars of the files that are still generated.
            if old.suffix in (".res", ".gdshader", ".tscn") and not (built / old.name).exists():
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
