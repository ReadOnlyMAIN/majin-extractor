"""Extract map LPT, SQB tracks and VTG meshes, then bake Godot resources."""

import argparse
import json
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
    texture_slots: dict[int, int] = field(default_factory=dict)
    morph_pairs: dict[int, int] = field(default_factory=dict)

    @property
    def name(self):
        return f"map{self.number:03d}"

    @property
    def target(self):
        return Path("original_files/decoded/map") / self.name / "vfx"



HERE = Path(__file__).resolve().parent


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
                    texture_slot = profile.texture_slots.get(model, raw[238])
                    node.update(model=model, texture=texture_slots[str(texture_slot)])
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


def track(seq, node):
    raw = bytes.fromhex(node["raw"])
    pool = bytes.fromhex(seq["pool_hex"])
    kind = node["type"]
    count, duration = struct.unpack_from(">2H", raw, 88)
    offset = {4: 0x118, 5: 0x138, 6: 0x15c}[kind]
    appearance = controller(raw, pool, offset, duration, True)
    dynamics = controller(raw, pool, 0xbc, duration)
    motion = controller(raw, pool, 0x8c, duration)
    return dict(count=count, duration=duration, appearance=appearance, dynamics=dynamics,
                motion=motion, mask=struct.unpack_from(">I", raw, offset - 16)[0],
                blend=list(raw[232:234]), orientation=raw[229], loop=struct.unpack_from(">2H", raw, 96))


def animation_keys(node):
    """Bake the source channels to four RGBA texels per tick, lengths in metres."""
    tracks = node["tracks"]
    kind = node["type"]
    distance = velocity = gravity = 0.0
    keys = []
    for appearance, dynamics, motion in zip(tracks["appearance"], tracks["dynamics"], tracks["motion"]):
        x = appearance[1]
        y = appearance[2] if kind == 6 else x
        if kind == 5:
            # Channel 2 can be keyed independently, including constant-width streaks.
            y = appearance[2] if tracks["mask"] & 4 else x
        z = appearance[3] if kind == 6 else 1
        rotation = appearance[6] if kind != 4 else 0
        uv = appearance[7:11] if kind == 6 else [0] * 4
        morph = appearance[19] if kind == 6 else 0
        keys.append([*appearance[0], x, y, z, rotation, *uv, distance / 100, gravity / 100, morph,
                     appearance[5] if kind == 6 else 0])
        distance += motion[2] * dynamics[1]
        velocity += dynamics[0]
        gravity += velocity
    return keys


def layers(payload):
    for group in payload["groups"]:
        for number in group["effects"]:
            seq = payload["effects"][str(number)]
            nodes = seq["nodes"]
            for j, node in enumerate(nodes):
                if node is None:
                    continue
                kind = node["type"]
                if kind not in (4, 5, 6):
                    continue
                raw = bytes.fromhex(node["raw"])
                tracks = node["tracks"]
                keys = animation_keys(node)
                parent = node["parent"]
                position = [0, 0, 0]
                params = None
                while parent is not None:
                    ancestor = nodes[parent]
                    if "position" in ancestor:
                        position = ancestor["position"]
                        break
                    if params is None:
                        params = ancestor.get("parameters")
                    parent = ancestor["parent"]
                model = 0
                rect = [0, 0, 1, 1]
                span = [1, 1]
                frames = 1
                alternate = rect
                if kind == 6:
                    model = node["model"]
                    texture = node["texture"]
                else:
                    shape = seq["shapes"][raw[228] if kind == 5 else raw[229]]
                    frames = len(shape["regions"])
                    rect = shape["regions"][0]
                    if frames == 2:
                        alternate = shape["regions"][1]
                    vertices = shape["vertices"]
                    sizes = [max(vertices[a::3]) - min(vertices[a::3]) for a in range(3)]
                    span = [max(sizes[0], sizes[2]), sizes[1]]
                    texture = shape["texture"]
                yield dict(effect=number, node=j, model=model, texture=texture, frames=frames, group=group,
                           position=position, params=params, span=span, rect=rect, alternate=alternate, keys=keys,
                           count=tracks["count"], duration=tracks["duration"], blend=tracks["blend"],
                           orientation=tracks["orientation"], loop=tracks["loop"], kind=kind)


def vector(values):
    return f'Vector{len(values)}(' + ", ".join(f"{v:.8g}" for v in values) + ")"


def convert(source, stage, godot):
    payload = json.loads((source / "source.json").read_text())
    destination = MapProfile(int(payload["map"])).target
    target = stage / destination
    target.mkdir(parents=True, exist_ok=True)
    (stage / "project.godot").write_text("config_version=5\n")
    items = list(layers(payload))
    rows, textures = [], sorted({item["texture"] for item in items})
    for item in items:
        keys = item.pop("keys")
        if keys not in rows:
            rows.append(keys)
        item["row"] = rows.index(keys)
    # Godot Image.set_pixel truncates when writing RGBAH. Round to nearest first.
    half = struct.Struct(">12e")
    for row in rows:
        for key in row:
            key[4:] = half.unpack(half.pack(*key[4:]))
    models = sorted({item["model"] for item in items} - {0})
    job = dict(rows=rows, textures=textures, models=payload["models"], used_models=list(map(str, models)),
               morph_pairs=payload["morph_pairs"], destination=f"res://{destination.as_posix()}/",
               width=max(map(len, rows)), source=str(source.resolve()))
    (stage / "job.json").write_text(json.dumps(job, allow_nan=False))
    subprocess.run([godot, "--headless", "--path", stage, "--log-file", stage / "bake.log", "--script", HERE / "bake_map_vfx.gd"],
                   check=True, timeout=90)
    header = ["[gd_scene format=3]"]
    body = ['[node name="MapEffects" type="Node3D"]']
    resources = ['[sub_resource type="QuadMesh" id="quad"]', 'size = Vector2(1, 1)']

    def external(name, kind, extension="res"):
        filename = f"{name}.{extension}"
        if not (target / filename).is_file():
            raise ValueError(f"Missing resource {filename}")
        header.append(f'[ext_resource type="{kind}" path="res://{destination.as_posix()}/{filename}" id="{name}"]')

    shader = (HERE.parents[1] / "godot/utility/map_vfx.gdshader").read_text()
    for mode in ("mix", "add"):
        (target / f"{mode}.gdshader").write_text(shader.replace("blend_mix", f"blend_{mode}"))
        external(mode, "Shader", "gdshader")
    external("tracks", "Texture2D")
    for key in textures:
        external(f"texture_{key}", "Texture2D")
    for key in models:
        external(f"mesh_{key}", "ArrayMesh")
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
        effect, key, model = item["effect"], item["texture"], item["model"]
        count = item["count"]
        emitter = item["params"] or [0] * 12
        radius, length = emitter[:2]
        spread = [v / 100 for v in (radius, radius, length)]
        mode = "add" if item["blend"][0] == 1 else "mix"
        params = dict(atlas=f'ExtResource("texture_{key}")', tracks='ExtResource("tracks")',
                      region=vector(item["rect"]), alternate=vector(item["alternate"]),
                      span=vector([v / 100 for v in item["span"]]),
                      spread=vector(spread), axes=vector(emitter[2:5]),
                      angles=vector(emitter[5:8]), arc=vector(emitter[8:11]),
                      pitch_range=emitter[11], amount=count, model=model,
                      morph=str(str(model) in payload["morph_pairs"]).lower(),
                      duration=item["duration"], frames=item["frames"], row=item["row"],
                      sky=str(item["kind"] == 4).lower(), sky_depth=item["position"][2] / 100 if item["kind"] == 4 else 0,
                      horizontal=str(item["orientation"] == 0).lower())
        signature = (mode, *params.values())
        if signature not in materials:
            name = f"material_{len(materials)}"
            materials[signature] = name
            resources.extend([f'[sub_resource type="ShaderMaterial" id="{name}"]',
                              f'shader = ExtResource("{mode}")'])
            resources.extend(f"shader_parameter/{k} = {v}" for k, v in params.items())
        batch = f"batch_{model}_{count}"
        if batch not in batches:
            batches.add(batch)
            mesh = f'ExtResource("mesh_{model}")' if model else 'SubResource("quad")'
            buffer = ", ".join(["1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0"] * count)
            resources.extend([f'[sub_resource type="MultiMesh" id="{batch}"]',
                              'transform_format = 1', f'mesh = {mesh}', f'instance_count = {count}',
                              f'buffer = PackedFloat32Array({buffer})'])
        pos = [v / 100 for v in item["position"]]
        if item["kind"] == 4:
            pos = [v / 100 for v in item["group"]["center"]]
        margin = max(spread) * max(emitter[2:5]) + max(
            abs(k[12]) + abs(k[13]) + max(item["span"]) * max(abs(k[4]), abs(k[5])) / 100
            for k in rows[item["row"]])
        if item["kind"] == 4:
            margin = sum(v ** 2 for v in item["group"]["extent"]) ** 0.5 / 100
        body.extend([f'[node name="Layer{item["node"]}" type="MultiMeshInstance3D" parent="Effect{effect}"]',
                     f'position = {vector(pos)}', 'cast_shadow = 0', f'extra_cull_margin = {margin}',
                     f'metadata/sqb_blend = {vector(item["blend"])}',
                     f'metadata/sqb_loop = {vector(item["loop"])}',
                     f'material_override = SubResource("{materials[signature]}")',
                     f'multimesh = SubResource("{batch}")'])
    (target / "effects.tscn").write_text("\n".join(header + resources + body) + "\n")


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
        shutil.copytree(stage / profile.target, project / profile.target, dirs_exist_ok=True)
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
            args.scene, args.parent = Path("castle_opening.tscn"), "Map513"
        if args.scene == Path("castle_opening.tscn") and args.parent == "Map513":
            prepare = remove_placeholders
    run(profile, args.root, args.out or Path(f"output/{profile.name}-vfx"), args.godot,
        args.project, args.scene, args.parent, prepare)


if __name__ == "__main__":
    main()
