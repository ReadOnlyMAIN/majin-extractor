"""Export nested title movie tracks as a Godot scene with shared local transforms."""

import argparse
import re
import shutil
import zlib
from pathlib import Path

from PIL import Image, ImageChops

if __package__:
    from .title_menu import Bits, IDENTITY, MOVIE, tags, uint16
else:
    from title_menu import Bits, IDENTITY, MOVIE, tags, uint16


def placements(records, length, allowed=range(49, 210)):
    """Expand PlaceObject2/3 and RemoveObject2 on the title's fixed depth tracks."""
    current = {}
    tracks = {}
    frame = 0
    for kind, body in records:
        if kind == 1:
            for depth, (key, matrix, opacity) in current.items():
                tracks[depth, key][frame] = (*matrix, opacity)
            frame += 1
            if frame == length:
                break
        elif kind == 28:
            current.pop(uint16(body), None)
        elif kind in (26, 70):
            flags = body[0]
            index = 2 if kind == 70 else 1
            depth = uint16(body[index:])
            index += 2
            if flags & 2:
                key = uint16(body[index:])
                index += 2
                if key not in allowed:
                    continue
                tracks.setdefault((depth, key), [(*IDENTITY, 0)] * length)
                matrix, opacity = IDENTITY, 1
            elif depth in current:
                key, matrix, opacity = current[depth]
            else:
                continue
            if flags & 4:
                bits = Bits(body[index:])
                matrix = bits.matrix()
                index += (bits.offset + 7) // 8
            if flags & 8:
                bits = Bits(body[index:])
                bits.read()  # Additive color terms are not used for opacity here.
                multiply = bits.read()
                width = bits.read(4)
                if multiply:
                    bits.read(3 * width)
                opacity = min(1, bits.read(width) / 256) if multiply else 1
            current[depth] = key, matrix, opacity
    return sorted(tracks.items())


def values(items):
    return ", ".join(f"{n:.7g}" for n in items)


def export(source, output):
    data = zlib.decompress((source / MOVIE).read_bytes()[8:])
    stage = Bits(data)
    if stage.signed_group(4) != [0, 25600, 0, 14400] or uint16(data[9:]) != 30 * 256:
        raise ValueError("Unexpected movie stage")
    records = list(tags(data, 13))
    definitions = {uint16(b): (t, b) for t, b in records if t in (2, 22, 32, 83, 39, 1001)}
    output.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(Path(__file__).resolve().parents[2] / "godot/main_menu/title_motion.gd",
                    output / "title_motion.gd")
    resources = set()
    tracks = {}
    nodes = []

    def texture(bitmap):
        if bitmap in resources:
            return
        resources.add(bitmap)
        with Image.open(source / f"{MOVIE}_I{bitmap:X}") as image:
            tile = image.convert("RGB")
        if bitmap == 188:
            mask = Image.new("L", (tile.width, 1))
            mask.putdata([min(255, 4 * min(i, tile.width - 1 - i)) for i in range(tile.width)])
            tile = ImageChops.multiply(tile, mask.resize(tile.size).convert("RGB"))
        tile.save(output / f"tile_{bitmap}.png")

    def build(parent, key, children, blend):
        for (depth, child), poses in children:
            if child in (49, 192, 209):
                continue
            mode = blend
            if key == 0:
                mode = "light" if 182 <= child <= 190 else "shade"
            name = f"Clip{child}_{depth}"
            path = name if parent == "." else f"{parent}/{name}"
            nodes.append(f'\n[node name="{name}" type="Node2D" parent="{parent}"]')
            if all(p == poses[0] for p in poses):
                nodes.append(f"transform = Transform2D({values(poses[0][:6])})")
                nodes.append(f"modulate = Color(1, 1, 1, {poses[0][6]})")
            else:
                label = f"clip_{key}_{depth}"
                tracks[label] = poses
                nodes.append(f'metadata/track = "{label}"')
            kind, body = definitions[child]
            if kind == 39:
                build(path, child, placements(tags(body, 4), uint16(body[2:])), mode)
                continue
            # This movie uses rectangular external bitmap fills. Skip vector
            # masks, duplicate mirrored fog and the unused solid black fills.
            if child == 127:
                continue
            seen = set()
            for match in re.finditer(rb"[AC](.)\0", body, re.DOTALL):
                bitmap = match[1][0]
                if bitmap in seen or bitmap == 126:
                    continue
                seen.add(bitmap)
                texture(bitmap)
                a, b, c, d, x, y = Bits(body[match.end():]).matrix()
                transform = values((a/20, b/20, c/20, d/20, x, y))
                material = "normal" if bitmap == 62 else mode
                nodes.extend([f'\n[node name="Tile{bitmap}" type="Sprite2D" parent="{path}"]',
                              f'texture = ExtResource("tile_{bitmap}")', 'centered = false',
                              f'transform = Transform2D({transform})'])
                if material != "normal":
                    nodes.append(f'material = SubResource("{material}")')

    build(".", 0, placements(records, uint16(data[11:])), "shade")
    # Assemble the six forest strips once. All animated pieces stay separate.
    forest = Image.new("RGB", (1280, 560))
    for bitmap, x, y in [(48, 0, 0), (47, 1024, 0), (46, 0, 512),
                         (44, 1024, 512), (45, 0, 544), (43, 1024, 544)]:
        with Image.open(source / f"{MOVIE}_I{bitmap:X}") as image:
            forest.paste(image, (x, y))
    forest.save(output / "grove.png")
    resources.add("grove")
    lines = ['[gd_scene format=3]', '',
             '[ext_resource type="Script" path="res://main_menu/motion/title_motion.gd" id="script"]']
    for bitmap in sorted(resources, key=str):
        filename = "grove" if bitmap == "grove" else f"tile_{bitmap}"
        lines.append(f'[ext_resource type="Texture2D" path="res://main_menu/motion/{filename}.png" id="tile_{bitmap}"]')
    lines.extend(['', '[sub_resource type="CanvasItemMaterial" id="shade"]', 'blend_mode = 3',
                  '', '[sub_resource type="CanvasItemMaterial" id="light"]', 'blend_mode = 1',
                  '', '[node name="TitleMotion" type="Node2D"]', 'script = ExtResource("script")'])
    for label, poses in tracks.items():
        lines.append(f'metadata/{label} = PackedFloat32Array({values(v for pose in poses for v in pose)})')
    lines.extend(['', '[node name="Grove" type="Sprite2D" parent="."]', 'position = Vector2(-3, 77)',
                  'centered = false', 'texture = ExtResource("tile_grove")'])
    (output / "title_motion.tscn").write_text("\n".join(lines + nodes) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    export(args.source, args.output)
