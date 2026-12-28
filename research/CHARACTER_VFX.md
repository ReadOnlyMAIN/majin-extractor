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
| 900, 901, 902 | floor puddle (ten seconds) and small popping bubbles, offset 200 cm below the joint | the bubble layer of 900 makes the small drops under the drips; the puddle layer is not shown, the captures have none that large |
| 139 | bundle of tar strands, stretched from a joint | sticky tar between a lifted heel and the floor (`character_vfx.gd`); its joints also carry the drips (`chr300_drips*.gdshader`) |
| others | particles of the character bank | in `vfx/effects.tscn`, started with `CharacterVfx.play()` |

## Joints of the transform nodes

Byte 19 of a type 1 node is its binding and 30, 34 (big endian words) its joints:

| Binding | Meaning |
| --- | --- |
| 2 | follows the first joint |
| 4 | stretches the mesh from the first joint to the second |
| 6 | stretches the mesh from the joint to the place where the effect was started (PPU 0x56c174) |

They are kept in the `sqb_binding` and `sqb_joints` metadata of the layers. `play()`
does not use them yet: it plays the whole sequence at the given transform. Meshes with
byte 268 set to 1 receive their size from the game code (PPU 0x57b838), through the
`stretch` instance uniform. The bindings are read by the jump table
of PPU 0x56bc90. Both stretches point the Z axis along the two ends and write their
distance in the Z scale alone (0x56c5e8 to 0x56c60c): the width never changes.

## Reconstructions

- The drips under the joints of effect 139. The capture shows three thin strands which
  grow, break off at the top and fall, which the bundle of 139 does not do. The strand is
  the sprite of effect 417 (texture 235), which has the same cycle but belongs to the tar
  on the hero. The timing, width and grey tint are fitted on the capture. The code
  starting these drips on the enemies was not found.
- The sticky tar replays effect 139 without any added tint, fade or thinning. Its alpha
  track rises from 0 to 1 in 10 ticks, holds until tick 34, falls to 0.1 at tick 48 and
  fades out by tick 65, over a constant grey of 0.47. The narrow end is on the heel.
  Fitted on `game_files/references/tar_steps_chr300_vfx.mp4`: the start, when a heel leaves
  the floor (nothing at the landing), and the speed. The strands are full after 5 frames
  and gone after about 22, which is 60 ticks per second; the maps use 30. The table names
  other joints for 139, the heels come from the capture.
- The size, pace and flattening of the drops.
- The lit program (119 in the shader file, engine 64) draws `texture * (colour + light *
  highlight)` and applies the alpha without gain (`cRatio.y` is 1, PPU 0x592e10). The
  light, its exponent and the overall gain are set at run time: the scene lights and an
  exponent of 24 stand in for them. The highlight ramp ignores the console offset.

## Tar materials

| Effect node | Console program | Textures |
| --- | --- | --- |
| puddle | offset, lit (engine 64) | 78 colour, 68 offset, 69 normal map |
| bubbles | two weight blend and highlight (engine 53) | 78 colour, 76 mask (alpha weight, channel 18), 77 highlight ramp |

See `MAP513_VFX.md` for the node bytes which select them.

## Not exported

Some sequences use a vertex format, an unresolved reference or node types which
are not decoded. `vfx/effects.json` lists them with the skipped layers.
