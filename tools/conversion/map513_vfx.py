"""Castle-specific bindings and backwards-compatible map513 entry point."""

import re

from . import map_vfx
from .map_vfx import convert, layers, placements, slots

# The fish controller addresses two related GOB meshes. Mesh 113 uses a
# separate texture binding in both castle torch sequences.
CASTLE = map_vfx.MapProfile(513, mesh_slots={(1831, 0): 1}, texture_slots={113: 4},
                            morph_pairs={1036: 1037})
TARGET = CASTLE.target


def extract(root, out):
    map_vfx.extract(root, out, CASTLE)


def remove_placeholders(scene):
    scene = re.sub(r'\[sub_resource type="Shader" id="Shader_ember"\].*?size = Vector2\(0.44, 0.62\)\n\n',
                   '', scene, flags=re.S)
    scene = re.sub(r'\[node name="Flame" type="MeshInstance3D" parent="(?:Left|Right)Sconce\d+"[^\n]*\n'
                   r'(?:[^\n]+\n)*?mesh = SubResource\("Mesh_flame"\)\n\n', '', scene)
    if "Mesh_flame" in scene:
        raise ValueError("Unexpected placeholder flame layout")
    return scene


def integrate(scene):
    return map_vfx.integrate_scene(remove_placeholders(scene), CASTLE, "Map513")


def main():
    map_vfx.main(default=513)


if __name__ == "__main__":
    main()
