# Castle particle extraction

Run from the extractor root with the decompressed KB and the resident PS3 banks available.

```sh
.venv/bin/python -m tools.conversion.map513_vfx --project ../../Godot/majin-godot --godot "$PWD/output/Godot_v4.8-stable_linux.x86_64"
.venv/bin/python -m unittest tests.test_map513_vfx
output/Godot_v4.8-stable_linux.x86_64 --headless --path ../../Godot/majin-godot --script "$PWD/tools/validation/map513_vfx.gd"
```

Omit `--project` to stop after extraction. The intermediate directory
`output/map513-vfx` contains the PNGs and `source.json`. The latter retains
the original SQB records, key pools, hierarchy, sparse bindings, decoded
channels, GOB triangles and LPT values. The last step installs the native
resources in `original_files/decoded/map/map513/vfx` and instances
`effects.tscn` under `Map513` in `levels/castle_opening/castle_opening.tscn`. The existing
map transform applies once. Four placeholder flame meshes are removed.

## Evidence

The four LPT groups reference eleven map sequences plus sky sequence 1542.
The common bank supplies shared textures and mesh 113. Texture and model
directories use compact lists. SQB tables at 0x90 and 0x94 preserve empty
slots. For example, 1782 uses slots 1, 3 and 4 for textures 3, 17 and 202.
VTG GOB records use 24-byte vertices and either triangles or strips.
The non-degenerate face count is checked against every model header.

Type 4, 5 and 6 records store two big-endian shorts at 0x58 and 0x5a: the
maximum number of live particles and their duration. Motion and dynamics
controllers are at 0x8c and 0xbc. The appearance controller is at 0x118,
0x138 or 0x15c respectively. The two masks 16 and 12 bytes before each
controller select active and sampled channels. Active unsampled channels
have a float32 base and increment. Sampled channels use half floats and
packed RGBA8, aligned to words.

## Runtime semantics read from the executable

Addresses belong to the examined disc build of `EBOOT.elf`.

| PPU address | Behaviour |
| --- | --- |
| 0x56046c | Emission accumulates `rate + random * range` per tick, capped by the node count |
| 0x55fa88 | Speed is `base + random * range`. Lifetime is duration plus 0..byte 66 |
| 0x562a58 | Position adds `direction * speed * channel 1`. Gravity adds `channel 0 * elapsed ticks` |
| 0x565fdc | Byte 18 selects alpha (0, 3), additive (4), opaque (1) or custom (2) blending |
| 0x55d474 | A type 2 node is a 13 channel controller at +20 |
| 0x55e61c | Spawn radius, centred pitch and yaw, axis scale and direction mode |
| 0x57631c | Byte 231 masks the X, Y and Z particle rotations |
| 0x5751e0 | Controller evaluation |

Motion channels are rate, rate range, speed and speed range. Dynamics channel 0
is gravity and channel 1 a speed multiplier, not drag. Appearance channels are
RGBA, scale X, Y, Z and Euler X, Y, Z. Scale applies after rotation. Sprite
corners come from the shape and keep their pivot and plane. Byte 229 selects a
world (0), camera (1) or vertical axis (3) billboard. A type 1 node stores the
position and Euler rotation of the emitter, whose forward axis is +Z.

The torch flame illustrates these rules: its quad lies in the YZ plane, a
quarter turn yaw brings it to the camera, and its sampled roll is masked out.

The converter bakes five RGBAH texels per tick and a stateless MultiMesh
shader replays them without a per-frame script.

Alpha blended layers receive the Godot scene lights and light probes, with a
viewer facing normal. Additive and sky layers stay unshaded. This is a choice
for integration in a relit scene, not behaviour read from the executable.

## Interpretation limits

The semantics above come from static reading of the code, checked against the
reference capture. They have not been compared with a running emulator.

- Inferred: 30 ticks per second, the spherical axis order, the velocity
  alignment of byte 86, flipbooks spread over the lifetime, persistent looping
  for type 6 meshes and the sky distance scale.
- Not converted: particles emitted by other particles (three nodes), the
  screen distortion mesh (texture 1008), bounce and collision, dynamics
  channels 2 to 7, type 17 logic, area activation and soft particles.
- The random generator differs, so individual particles do not match.
- Only map513 has been exercised. Skipped nodes are listed in `skipped.json`.

## Shared map pipeline

The shared entry point for the same export is

```sh
.venv/bin/python -m tools.conversion.map_vfx --map 513 --project ../../Godot/majin-godot --godot "$PWD/output/Godot_v4.8-stable_linux.x86_64"
```

Without a project the command extracts only. With a project,
`--resources-only` skips scene integration. A project-relative `--scene`
and a direct child `--parent` select the target explicitly. Only 513 has
a default scene. Other map IDs default to generating resources when a
project is provided. Each map has its own output directory.

`MapProfile` supplies the bank names, mesh and texture slot overrides and
morph pairs. The castle wrapper holds the known exceptions and placeholder
cleanup. The resource baker reads its paths and morph bindings from the job.
The shared converter assumes the two known LPT layouts and the SQB/GOB
formats described above. Repeated placements need an adapter. Additional
controller types and bank layouts need verification before supporting
another map. Only map513 has been tested.

The repeatability test performs two exports into the same temporary
project and checks file contents and instance count. Run it with the local
PS3 files and the Godot binary at the path above.
