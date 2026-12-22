"""Decode the CHR300 helmet flare and hanging tar from the local PS3 banks."""
import json
import struct

from PIL import Image

from .godot_export import GODOT_UTILITY_DIR, _write_shader_material
from .menu_effects import decode, texture_index
from .texture_import import configure_texture_import


def sequence(bank, number):
    directory = 128 + struct.unpack_from(">I", bank, 0xA8)[0]
    count = struct.unpack_from(">I", bank, directory + 4)[0]
    for index in range(count):
        effect, offset = struct.unpack_from(">H6xI", bank, directory + 12 + index * 12)
        if effect == number:
            start = directory + offset
            magic, size = struct.unpack_from(">4s4xI", bank, start)
            if magic != b"sqb " or size < 0xA4 or start + size > len(bank):
                raise ValueError(f"Invalid sequence {number}")
            return bank[start:start + size]
    raise ValueError(f"Missing sequence {number}")


def eye_layers(bank):
    _, effects = texture_index(bank)
    if effects.get(172) != [3]:
        raise ValueError("Unexpected CHR300 flare binding")
    data = sequence(bank, 172)
    start = struct.unpack_from(">I", data, 0x9C)[0] + 4
    # Two 61-key RGBA tracks followed by four bytes of alignment.
    end = struct.unpack_from(">I", data, 0xBC)[0]
    if data[14] != 2 or end - start != 492 or end > len(data):
        raise ValueError("Unexpected CHR300 flare key layout")
    return Image.frombytes("RGBA", (61, 2), data[start:end - 4])


def drip_bones(data):
    """Match the typed effect and joint fields in the CHR300 SME records."""
    field = bytes.fromhex("cefdd5b6 008b 1a1dec49")
    result = []
    offset = data.find(field)
    while offset >= 0:
        result.append(struct.unpack_from(">H", data, offset + len(field))[0])
        offset = data.find(field, offset + len(field))
    if len(result) != 5 or len(set(result)) != 5:
        raise ValueError("Unexpected CHR300 drip attachments")
    return result


def drip_curve(bank):
    data = sequence(bank, 139)
    start = struct.unpack_from(">I", data, 0x9C)[0] + 20
    keys = data[start:start + 66 * 4]
    if len(keys) != 264 or keys[::4] != bytes([120]) * 66:
        raise ValueError("Unexpected CHR300 drip key layout")
    return Image.frombytes("RGBA", (66, 1), keys)


def write_vfx(kb, common, destination):
    local = (kb / "vfx/kb_enm300.resource_5e36d32b").read_bytes()
    bank = (common / "kb_common.vpc").read_bytes()
    textures, effects = texture_index(bank)
    if effects.get(139) != [70, 132]:
        raise ValueError("Unexpected CHR300 drip textures")
    pixels = (common / "kb_common.vtg").read_bytes()
    bones = drip_bones((kb / "effect/chr300").read_bytes())
    for name, images in (
        ("eye", {"flare": decode(pixels, textures[3]), "layers": eye_layers(local)}),
        ("drips", {"strand": decode(pixels, textures[70]), "strand_normal": decode(pixels, textures[132]),
                   "curve": drip_curve(bank)}),
    ):
        paths = {}
        for key, image in images.items():
            paths[key] = f"textures/{name}_{key}.png"
            path = destination / paths[key]
            image.save(path)
            configure_texture_import(path, {
                "compress/mode": "0", "compress/normal_map": "2",
                "detect_3d/compress_to": "0", "process/fix_alpha_border": "false",
                "mipmaps/generate": "true" if image.height > 2 else "false",
            })
        _write_shader_material(destination / f"materials/{name}.tres",
                               f"{GODOT_UTILITY_DIR}/chr300_{name}.gdshader", paths, {}, {})
    path = destination / "materials/material_bindings.json"
    manifest = json.loads(path.read_text())
    manifest["tar_drip_bones"] = bones
    path.write_text(json.dumps(manifest, indent=2) + "\n")
