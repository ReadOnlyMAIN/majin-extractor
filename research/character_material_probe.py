"""Cross-check PS3 character DDM records and optional Godot surface observations.

Run from the repository root with python3 research/character_material_probe.py.
The independent table reader uses only the geometry boundary and material count.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.conversion.ddm.skinned import (  # noqa: E402
    decode_skinned_geometry, decode_skinned_skeleton, discover_character_motion,
    find_skinned_geometry_header, parse_character_materials,
)

CHARACTERS = ROOT / "game_files/decompressed/KB/chara"


def string_at(data, offset, end):
    size, = struct.unpack_from(">I", data, offset)
    stop = offset + 4 + size
    if not size or stop > end or data[stop - 1] or b"\0" in data[offset + 4:stop - 1]:
        raise ValueError("Invalid counted string")
    return data[offset + 4:stop - 1].decode("ascii"), stop


def read_record(data, offset, end):
    name, cursor = string_at(data, offset, end)
    if not name:
        raise ValueError("Missing material name")
    slots = []
    for _ in range(4):
        texture, cursor = string_at(data, cursor, end)
        slots.append(texture)
        cursor += 32
    # Keep eleven bytes opaque. Only the following fields are compared.
    cursor += 11
    if cursor + 157 > end:
        raise ValueError("Truncated material")
    mode, key, variant = struct.unpack_from(">BII", data, cursor)
    values = struct.unpack_from(">11f", data, cursor + 9)
    return {
        "name": name, "offset": offset, "slots": slots, "mode": mode,
        "key": f"0x{key:08x}", "variant": variant,
        "parameter_offset": cursor + 9, "values": values,
    }, cursor + 157


def find_table(data, end, count):
    """Require a unique complete chain. Do not select by name, key or float values."""
    matches = []
    token = struct.pack(">I", count)
    start = data.find(token, 0, end)
    while start >= 0:
        cursor = start + 4
        records = []
        try:
            for _ in range(count):
                record, cursor = read_record(data, cursor, end)
                records.append(record)
            if cursor == end:
                matches.append(records)
        except (ValueError, struct.error):
            pass
        start = data.find(token, start + 1, end)
    if len(matches) != 1:
        raise ValueError(f"Expected one material table, found {len(matches)}")
    return matches[0]


def coincident_parts(geometry):
    """Compare complete ordered corners, keeping skinning and ignoring color."""
    vertices = geometry["vertices"]
    keys = ("position", "normal", "tangent", "bitangent", "uv", "joints", "weights")
    attributes = [tuple(vertex[key] for key in keys) for vertex in vertices]
    seen = {}
    matches = []
    for part in geometry["mesh_parts"]:
        corners = [i for triangle in part["triangles"] for i in triangle]
        if not corners:
            continue
        signature = tuple(attributes[i] for i in corners)
        colors = tuple(vertices[i]["color"] for i in corners)
        index = part["material_index"]
        if signature in seen:
            first, previous = seen[signature]
            matches.append({
                "materials": [first, index], "triangles": len(corners) // 3,
                "changed_colors": sum(a != b for a, b in zip(previous, colors)),
                "first_colors": [f"{previous[0]:08x}", f"{colors[0]:08x}"],
            })
        else:
            seen[signature] = index, colors
    return matches


def orientation_counts(geometry):
    """Compare mean vertex axes with geometric normals and UV derivatives."""
    import numpy as np

    vertices = geometry["vertices"]
    pos, uv, normal, tangent, bitangent = (
        np.asarray([v[key] for v in vertices])
        for key in ("position", "uv", "normal", "tangent", "bitangent")
    )
    faces = np.asarray([t for p in geometry["mesh_parts"] for t in p["triangles"]])
    i, j, k = faces.T
    e, f = pos[j] - pos[i], pos[k] - pos[i]
    u, v = (uv[j] - uv[i]).T
    s, w = (uv[k] - uv[i]).T
    det = u * w - v * s
    cross = np.cross(e, f)
    valid = (np.linalg.norm(cross, axis=1) > 1e-7) & (abs(det) > 1e-8)
    du = (e * w[:, None] - f * v[:, None]) * np.sign(det[:, None])
    dv = (f * u[:, None] - e * s[:, None]) * np.sign(det[:, None])

    def positive(direction, axis):
        dots = (direction * axis[faces].mean(axis=1)).sum(axis=1)
        return int((dots[valid] > 0).sum())

    return {
        "valid": int(valid.sum()), "normal": positive(cross, normal),
        "tangent": positive(du, tangent), "bitangent": positive(dv, bitangent),
        "swapped_tangent": positive(du, bitangent), "swapped_bitangent": positive(dv, tangent),
    }


def sample_alpha(directory, record, index, geometry):
    """Sample triangle UV centroids in the exported atlas, without filtering."""
    from PIL import Image

    path = directory / "textures" / (record["slots"][0] + ".png")
    with Image.open(path) as image:
        alpha = image.convert("RGBA").getchannel("A")
    samples = Counter()
    for part in geometry["mesh_parts"]:
        if part["material_index"] != index:
            continue
        for triangle in part["triangles"]:
            uv = [geometry["vertices"][i]["uv"] for i in triangle]
            u, v = (sum(axis) / 3 for axis in zip(*uv))
            value = alpha.getpixel((int((u % 1) * alpha.width), int((v % 1) * alpha.height)))
            samples["total"] += 1
            samples["below_half"] += value < 128
            samples["zero"] += value == 0
    return dict(samples)


def inspect(path, orientation=False, atlas_root=None):
    data = path.read_bytes()
    header = find_skinned_geometry_header(data)
    motion = discover_character_motion(path) or {}
    skeleton = decode_skinned_skeleton(data, motion.get("skeleton_bone_ids"))
    geometry = decode_skinned_geometry(data, header, skeleton)
    count = max(part["material_index"] for part in geometry["mesh_parts"]) + 1
    records = find_table(data, header["offset"], count)
    parsed = parse_character_materials(data, header["offset"], count)
    for record, legacy in zip(records, parsed, strict=True):
        if (record["name"] != legacy["name"] or record["offset"] != legacy["name_offset"]
                or list(filter(None, record["slots"])) != legacy["texture_references"]):
            raise ValueError(f"String disagreement in {path.name}: {record['name']}")
        block = legacy["phong"]
        record["offset_delta"] = block["offset"] - record["parameter_offset"] if block else None
        state = legacy["render_state"] or {}
        record["decoded_key"] = state.get("shader_key")
        if (record["slots"] != legacy.get("texture_slots") or record["mode"] != state.get("mode_value")
                or record["variant"] != state.get("variant_word")):
            raise ValueError(f"State or slot disagreement in {path.name}: {record['name']}")
    if atlas_root:
        for index, record in enumerate(records):
            if record["values"][10] == 1000:
                record["alpha_samples"] = sample_alpha(
                    atlas_root / path.name, record, index, geometry
                )
    markers = Counter()
    same_uv = 0
    for section in geometry["sections"]:
        stride = 24 if struct.unpack_from(">I", data, section["offset"] + 4)[0] == 7 else 28
        for i in range(section["vertex_count"]):
            pos = section["attribute16_offset"] + 16 * i + 12
            uv = section["position_offset"] + stride * i + 16
            word = data[pos:pos + 4]
            markers[word] += 1
            if word != bytes.fromhex("00003c00") and word == data[uv:uv + 4]:
                same_uv += 1
    return {
        "coincident": coincident_parts(geometry),
        "orientation": orientation_counts(geometry) if orientation else {},
        "vertices": len(geometry["vertices"]),
        "triangles": sum(len(part["triangles"]) for part in geometry["mesh_parts"]),
        "layouts": [struct.unpack_from(">I", data, s["offset"] + 4)[0]
                    for s in geometry["sections"]],
        "trailer": len(data) - geometry["end_offset"],
        "declared_bones": skeleton["transform_count"], "decoded_bones": skeleton["joint_count"],
        "nondefault_matching_uv": same_uv,
        "different_marker": sum(markers.values()) - markers[bytes.fromhex("00003c00")],
        "materials": records,
    }


def scan(orientation=False, atlas_root=None):
    for path in sorted(CHARACTERS.glob("*/*")):
        if path.is_file():
            with path.open("rb") as stream:
                if stream.read(4) == b"\x00ddm":
                    yield path.name, inspect(path, orientation, atlas_root)


def compare_surfaces(models, log):
    remaining = set(models)
    stats = Counter()
    mismatches = {}
    samplers = ("base_texture", "utility_texture", "normal_texture", "env_sphere_texture")
    for line in log.read_text().splitlines():
        if not line.startswith("AUDIT "):
            continue
        file, surfaces = json.loads(line[6:])
        name = Path(file).stem
        remaining.remove(name)
        model = models[name]
        stats["models"] += 1
        stats["surfaces"] += len(surfaces)
        triangles = sum(row["indices"] for row in surfaces) // 3
        if triangles != model["triangles"]:
            mismatches[name] = (model["triangles"], triangles)
        materials = {m["name"]: m for m in model["materials"]}
        if len(materials) != len(model["materials"]):
            raise ValueError(f"{name}: ambiguous material names")
        for row in surfaces:
            shader = Path(row.get("shader", "")).name
            if (shader.startswith("majin_multitexture") and row.get("use_utility_texture")
                    and not row.get("use_env_sphere_texture")):
                stats["utility_without_environment"] += 1
            if row["name"] not in materials:
                stats[f"unmatched_name/{name}"] += 1
                continue
            material = materials[row["name"]]
            for slot, sampler in zip(material["slots"], samplers):
                if slot != Path(row.get(sampler, "")).stem:
                    stats[f"slot_difference/{sampler}/{name}"] += 1
            if material["values"][10] == 1000:
                stats[f"exponent_1000/{shader}"] += 1
            key = int(material["key"], 16)
            if key & 0x200000 and shader != "player_darkness.gdshader":
                stats[f"darkness_bit_other_shader/{name}"] += 1
            if row.get("flow"):
                stats["flow_surfaces"] += 1
                if not row.get("use_tar_normal_texture") or not row.get(
                    "tar_normal_texture", ""
                ).endswith("/tar_globals/waterwave_n2.png"):
                    raise ValueError(f"Missing wave binding for {name}")
            if "axes" in row:
                expected = [-1 if key & bit else 1 for bit in (0x80, 0x100)]
                if expected != row["axes"]:
                    stats[f"axis_difference/{name}"] += 1
    if not stats["models"]:
        raise ValueError("No Godot observations")
    print("Godot observations", dict(sorted(stats.items())))
    print("Triangle differences (DDM, Godot)", mismatches)
    print("No matching GLB", sorted(remaining))


def audit_motion(model, first, last):
    """Count implicit local groups in every physical block for a bone ID range."""
    from tools.conversion.motion.export import parse_motion_package
    from tools.conversion.motion.pose import decode_curve_block, decode_transform_layout

    info = discover_character_motion(CHARACTERS / model / model)
    package = parse_motion_package(Path(info["package_path"]))
    skeleton = package.skeleton
    counts = Counter()
    for block in package.curve_blocks:
        layout = decode_transform_layout(decode_curve_block(block), skeleton.bone_count)
        for group in layout.groups:
            if first <= skeleton.bone_ids[group.joint] <= last:
                counts[group.path, "implicit" if group.implicit else "explicit"] += 1
    print(model, "blocks", len(package.curve_blocks), "local groups", counts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--godot-log", type=Path)
    parser.add_argument("--orientation", action="store_true", help="Requires NumPy")
    parser.add_argument("--json", type=Path, help="Write per-model observations")
    parser.add_argument("--atlas-root", type=Path, help="Godot original_files/decoded/chara directory")
    parser.add_argument("--motion", nargs=3, metavar=("MODEL", "FIRST_ID", "LAST_ID"))
    args = parser.parse_args()
    if args.motion:
        name, first, last = args.motion
        audit_motion(name, int(first), int(last))
        return
    models = dict(scan(args.orientation, args.atlas_root))
    if not models:
        parser.error(f"No DDM files under {CHARACTERS}")
    materials = [m for model in models.values() for m in model["materials"]]
    print("Models", len(models), "materials", len(materials))
    for field in ("vertices", "triangles", "different_marker", "nondefault_matching_uv"):
        print(field, sum(model[field] for model in models.values()))
    print("Layouts", Counter(n for model in models.values() for n in model["layouts"]))
    print("Trailers", Counter(model["trailer"] for model in models.values()))
    print("Modes", Counter(m["mode"] for m in materials))
    print("Parameter offsets (decoder minus probe)", Counter(m["offset_delta"] for m in materials))
    print("Missing or different keys", sum(m["decoded_key"] != m["key"] for m in materials))
    print("Slots", Counter("".join(str(int(bool(s))) for s in m["slots"]) for m in materials))
    if args.atlas_root:
        print("Alpha samples", sum((Counter(m.get("alpha_samples", {})) for m in materials), Counter()))
    if args.orientation:
        print("Orientation", sum((Counter(v["orientation"]) for v in models.values()), Counter()))
    for name, model in models.items():
        if model["coincident"]:
            print(name, model["coincident"])
    if args.godot_log:
        compare_surfaces(models, args.godot_log)
    if args.json:
        args.json.write_text(json.dumps(models, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
