"""Decode the CHR300 helmet flare and the hanging tar from the local PS3 banks."""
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


def _write_material(destination, name, images):
    paths = {}
    (destination / "textures").mkdir(parents=True, exist_ok=True)
    (destination / "materials").mkdir(parents=True, exist_ok=True)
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


def write_eye(kb, common, destination):
    """Write the helmet flare of CHR300."""
    local = (kb / "vfx/kb_enm300.resource_5e36d32b").read_bytes()
    bank = (common / "kb_common.vpc").read_bytes()
    textures, _ = texture_index(bank)
    pixels = (common / "kb_common.vtg").read_bytes()
    _write_material(destination, "eye", {"flare": decode(pixels, textures[3]), "layers": eye_layers(local)})


def write_drips(common, destination):
    """Write the hanging tar material shared by the tar enemies.

    Effect 139 names the joints. The strand itself is the sprite of effect 417, which has
    the outline of the drips seen on the console.
    """
    bank = (common / "kb_common.vpc").read_bytes()
    textures, effects = texture_index(bank)
    if effects.get(417) != [235]:
        raise ValueError("Unexpected tar strand texture")
    pixels = (common / "kb_common.vtg").read_bytes()
    _write_material(destination, "drips", {"strand": decode(pixels, textures[235])})
