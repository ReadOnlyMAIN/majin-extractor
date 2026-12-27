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
| 0x577e14 | Byte 229 orientation, also used by meshes (0x57abf0): 0 world, 1 camera, 2 and 3 axis locked, 5 unread |
| 0x5751e0 | Controller evaluation |

Motion channels are rate, rate range, speed and speed range. Dynamics channel 0
is gravity and channel 1 a speed multiplier, not drag. Appearance channels are
RGBA, scale X, Y, Z and Euler X, Y, Z. Mesh scale applies before rotation. Sprite
corners come from the shape and keep their pivot and plane. Byte 229 selects a
world (0), camera (1) or vertical axis (3) billboard. A type 1 node stores the
position and Euler rotation of the emitter, whose forward axis is +Z.

Mesh 113 hangs over every torch. Its first texture slot is 16, which is not a
sequence texture: 0x569e7c resolves 16 to 30 to engine render targets. It is a
camera facing heat haze that samples the screen, and channel 20 (-0.02 to
-0.007) is presumably its strength. An earlier version drew the ember texture
on it, which showed large sparks orbiting the flame. Mesh orientation mode 4
(fish and part of the water) is not converted.

## Sprite vertices and birth values

Code around these addresses uses the TOC `0xe88f18`, not the one of the
loader code.

| PPU address | Behaviour |
| --- | --- |
| 0x57dd68 | Draws the type 5 sprites. The quad arrives built in world space |
| 0x5811c4 | Builds five vertices per sprite (four corners and a centre fan) |
| 0x581844, 0x58359c to 0x583634 | Byte 233 combines the scale tracks with the birth scale: size = birth + tracks. Modes 1 to 5 expand like emitter scale modes, mode 0 adds 1 |
| 0x58238c, 0x581c74 | Byte 234 set: rotate then scale. Clear: scale then rotate |
| 0x55cd80, 0x55d440 | A 6 channel controller at +0x108 gives the random birth scale (X, Y, Z) and Euler angles, each uniform from zero |
| 0x5819c4, 0x577db0 | Byte 239 is a mask of rotation axes negated at random |
| 0x582304 | Byte 240 is a mask of texture axes mirrored at random (U, V) |

The vertex programs are not in the executable. RPCS3's "Log shader programs"
option writes them out; the particle ones only transform the vertices built by
the PPU, so no size factor is applied on the GPU.

Before these rules were applied the torch flame was about 0.7 times the bowl
width in height, against about 1.0 to 1.1 in RPCS3 captures of the hall. It is
now about 0.85 to 0.9, measured by eye on a different camera. The game flame
is also whiter and has a wider red fringe.

The torch flame illustrates these rules: its quad lies in the YZ plane, a
quarter turn yaw brings it to the camera, and its sampled roll is masked out.

## Meshes and particles born from particles

The tar of sequences 1689 and 1690 combines streams on two crossed quads
(mesh 881), falling drops, floor puddles and a splash emitted by each puddle.

| PPU address | Behaviour |
| --- | --- |
| 0x57b778 to 0x57b960 | Meshes draw their random birth scale and angles from a controller at +0x12c |
| 0x57b7c8, 0x57b808 to 0x57c834 | Byte 232 is the scale mode of meshes, byte 233 that of sprites |
| 0x581848 to 0x583658 | Modes 1 to 5 expand the birth values with one shared draw: (a,a,a), (a,a,b), (a,b,a), (b,a,a), (a,b,c) |
| 0x577e14, jump table 0x577e64 | Orientation 5 copies the matrix of the draw context, taken to be the emitter transform |
| 0x55fea8 | Byte 66 lengthens the life of meshes as it does for sprites |
| 0x563240, 0x564ecc | Byte 74 loops a mesh particle from the tick at 0x60 to the one at 0x5e, forever when byte 75 is zero. The hanging tar strands rely on it |
| 0x560564 | Byte 65 set to 1 ties a child emission to the death of its parent. Otherwise the child stops once the parent has less life left than the child lasts |

Mode 3 keeps both widths of the crossed quads equal. A child whose particles
are all born with the parent is replayed by timing it with the parent seed and
starting it at the parent spawn point. Other child emissions are skipped. The
random negation of mesh rotations was not decoded and is not applied. The tar
has not been compared with a game capture.

The converter bakes five RGBAH texels per tick and a stateless MultiMesh
shader replays them without a per-frame script.

Byte 23 is the draw pass (PPU 0x5785f8) and becomes the material render
priority. Additive layers reproduce the sRGB sum of the console over black.
Alpha blended layers receive the Godot scene lights and light probes, with a
viewer facing normal, unless their sequence also has additive layers (fire).
Lighting is a choice for a relit scene, not behaviour read from the executable.

## Interpretation limits

The semantics above come from static reading of the code, checked against the
reference capture. They have not been compared with a running emulator.

- Inferred: 30 ticks per second, the spherical axis order, the velocity
  alignment of byte 86, flipbooks spread over the lifetime and the sky distance
  scale.
- Not converted: particles emitted over the life or at the death of other
  particles, the screen distortion meshes (water and torch heat haze), bounce and collision, dynamics
  channels 2 to 7, type 17 logic, birth values of type 4,
  the velocity and emitter variants of the sprite builder, area activation and soft particles.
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
