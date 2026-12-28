# Character effects

```sh
# Parameters and textures only, without Godot
python -m tools.conversion.character_vfx chr300 --out output/chr300-vfx
```

The Godot export (`tools.export --target godot`, `export_folder_to_godot`,
`import_ps3_characters`) adds these effects to any character with an effect table.

## Source data

`KB/effect/<name>` is an SME table. Each record names a state, an effect, a joint
and an offset in cm. Effects come from `kb_common.vpc` and `kb_enm<number>`.
The meaning of the state numbers and the code starting each effect are not decoded.

| Effect | Content | Use in Godot |
| --- | --- | --- |
| 900, 901, 902 | floor puddle (ten seconds) and small popping bubbles, offset 200 cm below the joint | trail of puddles and bubbles under the listed joints, both off by default (`traces_enabled`) |
| 139 | bundle of tar strands, stretched from a joint | its joints carry the drips (`chr300_drips*.gdshader`); the bundle itself is in `vfx/effects.tscn` |
| others | particles of the character bank | in `vfx/effects.tscn`, started with `CharacterVfx.play()` |

## Joints of the transform nodes

Byte 19 of a type 1 node is its binding and 30, 34 (big endian words) its joints:

| Binding | Meaning |
| --- | --- |
| 2 | follows the first joint |
| 4 | stretches the mesh from the first joint to the second |
| 6 | stretches the mesh from a single joint; the other end is not decoded (the floor is likely) |

They are kept in the `sqb_binding` and `sqb_joints` metadata of the layers. `play()`
does not use them yet: it plays the whole sequence at the given transform. Meshes with
byte 268 set to 1 receive their size from the game code (PPU 0x57b838), through the
`stretch` instance uniform. The meaning of the bindings is inferred from the joint
pairs, not from the code.

## Reconstructions

- The drips under the joints of effect 139. The capture shows three thin strands which
  grow, break off at the top and fall, which the bundle of 139 does not do. The strand is
  the sprite of effect 417 (texture 235), which has the same cycle but belongs to the tar
  on the hero. The timing, width and grey tint are fitted on the capture. The code
  starting these drips on the enemies was not found.
- Puddle spacing and the live limit (`character_vfx.gd`).
- The strands between feet and floor are entirely made up: no particle node of
  the examined sequences draws them. They are off by default (`strands_enabled`).
- The highlight ramp is lit by the scene lights without the console offset, and
  the exponent of the normal mapped highlight (24) is chosen.

## Tar materials

| Effect node | Console program | Textures |
| --- | --- | --- |
| puddle | offset, lit (engine 64) | 78 colour, 68 offset, 69 normal map |
| bubbles | two weight blend and highlight (engine 53) | 78 colour, 76 mask (alpha weight, channel 18), 77 highlight ramp |

See `MAP513_VFX.md` for the node bytes which select them.

## Not exported

Some sequences use a vertex format, an unresolved reference or node types which
are not decoded. `vfx/effects.json` lists them with the skipped layers.
