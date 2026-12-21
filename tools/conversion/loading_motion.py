"""Export the golden flower loop from the resident fgfx and fdds archives."""

import json
import shutil
import sys
import zlib
from pathlib import Path

from PIL import Image

from .menu_effects import SOURCE, decode, texture_index
from .vpc import sequences
from .title_motion import placements, tags, uint16, values


def export_effect(sequence, bank, textures, output):
    """Compile the gold variant's four screen-space tracks into a Godot scene."""
    shutil.copyfile(Path(__file__).resolve().parents[2] / "godot/main_menu/loading_effect.gd",
                    output / "loading_effect.gd")
    names = {1042: "halo", 1050: "sparkle", 1057: "mote", 1012: "dust"}
    header = ['[gd_scene format=3]',
              '[ext_resource type="Script" path="res://loading/loading_effect.gd" id="script"]']
    body = ['[node name="LoadingEffect" type="Node2D"]', 'script = ExtResource("script")']
    nodes = sequence["nodes"]
    for index in (17, 13, 14, 15):
        node = nodes[index]
        shape = sequence["shapes"][node["shape"]]
        key = shape["texture"]
        name = names[key]
        parent = nodes[node["parent"]]
        anchor = nodes[parent["parent"]] if parent["type"] == 2 else parent
        x, y, _ = anchor["position"]
        # Interpret the final angular pair as pitch and spread in radians.
        spread = parent["parameters"][11] if parent["type"] == 2 else 0
        radius = parent["parameters"][1] if parent["type"] == 2 else 0
        image = decode(bank, textures[key])
        u, v, w, h = shape["uv_rect"]
        region = (u * image.width, v * image.height, w * image.width, h * image.height)
        image.save(output / f"{name}.png")
        header.append(f'[ext_resource type="Texture2D" path="res://loading/{name}.png" id="{name}"]')
        vertices = shape["vertices"]
        # The glint is a diamond in the VPC quad, not an axis-aligned sprite.
        span = tuple(max(vertices[i::3]) - min(vertices[i::3]) for i in range(2))
        if key == 1050:
            span = tuple(side / 2**0.5 for side in span)
        keys = node["keys"]
        colors = values(channel / 255 for row in keys for channel in row[:4])
        scales = values(row[4] if len(row) == 6 else node["scale_hint"] for row in keys)
        body.extend([f'[node name="{name.title()}" type="Sprite2D" parent="."]',
                     f'texture = ExtResource("{name}")', 'region_enabled = true',
                     f'region_rect = Rect2({values(region)})',
                     f'position = Vector2({x}, {y})',
                     f'metadata/span = Vector2({values(span)})',
                     f'metadata/colors = PackedColorArray({colors})',
                     f'metadata/scales = PackedFloat32Array({scales})',
                     f'metadata/loop = Vector2i({values(node["loop_hint"])})',
                     f'metadata/spread = {spread}',
                     f'metadata/radius = {radius}',
                     f'metadata/speed = {node["motion_parameters"][2]}'])
    (output / "effect.tscn").write_text("\n".join(header + body) + "\n")


def export(source, output, effect_json=None):
    output.mkdir(parents=True, exist_ok=True)
    data = (SOURCE / "kb_common.vpc").read_bytes()
    textures, _ = texture_index(data)
    if effect_json:
        effect = json.loads(effect_json.read_text())
        if effect["effect"] != 1620 or effect["version"] != 1:
            raise ValueError("Expected the gold loading effect (1620, format 1)")
    else:
        effect = next(sequences(data, [1620]))[1]
    export_effect(effect, (SOURCE / "kb_common.vtg").read_bytes(), textures, output)
    data = zlib.decompress((source / "resident_loading").read_bytes()[8:])
    clips = {uint16(b): b for k, b in tags(data, 13) if k == 39}
    flower = clips[32]
    tracks = dict(placements(tags(flower, 4), uint16(flower[2:]), clips))
    poses = tracks[1, 31]
    with Image.open(source / "resident_loading_I1D") as image:
        image.convert("RGBA").save(output / "resident_loading_I1D.png")
    scene = f'''[gd_scene format=3]

[ext_resource type="Script" path="res://main_menu/motion/title_motion.gd" id="motion"]
[ext_resource type="Texture2D" path="res://loading/resident_loading_I1D.png" id="flower"]

[node name="LoadingMotion" type="Node2D"]
position = Vector2(1132, 114)
script = ExtResource("motion")
metadata/rotation_track = PackedFloat32Array({values(v for pose in poses for v in pose)})

[node name="Flower" type="Sprite2D" parent="."]
texture = ExtResource("flower")
offset = Vector2(0, -3)
metadata/track = "rotation_track"
'''
    (output / "motion.tscn").write_text(scene)


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
