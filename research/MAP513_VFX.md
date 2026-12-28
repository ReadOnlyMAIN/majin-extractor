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
(fish and part of the water) is approximated.

The heat haze is drawn as a screen offset. The next texture slot (byte 239)
selects a radial gradient whose blue and green channels, centred on zero,
scale channel 20. This follows the fragment programs captured with RPCS3 that
offset a lookup with a second texture; the program of this mesh itself was not
identified, so the formula is an inference. Godot copies the screen before
transparent objects, so the offset moves the level behind the flame but not
the other particles.

The additive variant scales bright warm light by `fire_balance`
(1.8, 0.38, 0.4). Without it the overlapping flame sprites saturate red and
green and turn yellow (median 242, 240, 151 on the flame against 255, 172, 109
in the RPCS3 capture of the hall). The console has colour multipliers in its
fragment constants and may grade the frame, neither of which was read, so this
value is fitted by eye and pixel statistics on that capture, not extracted. It
leaves faint halos and cold additive effects unchanged.

A scene left open in the editor keeps the previous materials while Godot
reloads the track texture, which draws wrong animation rows. Reload the scene
after an export.

## Alpha blending of dark matter

The console blends in sRGB, the Forward+ and Mobile renderers in linear space.
Over the dim castle, a black sprite then darkened about half as much (0.52 and
0.55 of the sRGB result on sequences 1709 and 1687). The mix and lit variants
raise the alpha of near black pixels, `1 - (1 - a)^2`, which measures 0.97 and
1.03. The correction fades out with brightness and is skipped by the
Compatibility renderer, which already blends in sRGB.

The sprite programs multiply the texture by the vertex colour, then `cRatio`
and the fog. No alpha multiplier was found in the mesh path (PPU 0x592bc0).
The sprite vertex colour code was not read.

## Depth fade and remaining data

PPU 0x5947c0 fills `cZ2W.w`, the inverse fade distance per centimetre: 0.01
when byte 32 is 1, the float at 40 otherwise. The soft programs multiply only
the alpha by `saturate((scene depth - depth) * cZ2W.w)`. Black smoke (1687,
1688, 1709) and the glows of 1783 therefore fade over a metre.

Sprite vertex colours (PPU 0x582b34) are the appearance RGBA, optionally mixed
with a per particle tint taken at run time, whose alpha can only lower the
result. No multiplier raises the opacity of the smoke.

| Data | Meaning | Converted |
| --- | --- | --- |
| Motion channels 4 and 5 | Response to external forces, used when the u16 at 106 is set (PPU 0x5630ec) | no: zero in the smoke, no external force here |
| Dynamics channel 2 | Read on an alignment path (0x563808), not identified | no |
| Dynamics channels 3 to 5 | Rotation of the velocity when byte 102 is 1 (0x563700) | no: byte 102 is zero in the checked mesh and smoke nodes |
| Dynamics channels 6 and 7 | Inputs of a child emission (0x5636e0) | no: zero here |
| Appearance channels 11 and 12 | Scroll of a third mesh texture (0x57c290), a normal map slot empty here | no |
| Appearance channel 18 | Second `cRatio` value, only uploaded for modes 2 and 4 | mode 2 only |
| Node type 10 | Sequence header without children | not needed to draw |
| Node type 17 (1831) | Childless logic node, not identified | no |

## Mesh programs

The fragment programs are in `KB/vfx/shader/vfx_kb_shader`; program 55 + n is
the engine id n. `cRatio` is filled by PPU 0x592bc0 from byte 273 of the node.

| Byte 273 | Result | Used by |
| --- | --- | --- |
| 0 | `tex0(uv0)` | streams, water veil, fish, drips |
| 1 | `mix(tex0(uv0), tex1(uv1), channel 17)` | ground mist (1717) |
| 2 | screen offset | heat haze |
| 3 | `tex0(uv0 + (n.bg - 0.5) * channel 17)`, alpha times `n.a`, `n = tex1(uv1)` | tar stream and foam |
| 4 | same programs as 3 (PPU 0x57b03c), but the normal map is offset by channel 18 instead of 17 (PPU 0x592de8) | hanging tar strands |

In modes 3 and 4 the lit program (engine 64) also moves the normal map by the same
offsets. Channels 11 and 12 scroll the normal map alone: read at PPU 0x57c284, not
followed through the vertex program.

On a mesh which does not sample the screen, byte 273 = 2 blends the colours of
`tex0` and `tex1` by channel 17 and their alphas by channel 18 (PPU 0x592f6c).
The draw routine (PPU 0x57ae94 onwards) then adds textures to these programs:

| Byte | Texture slot | Effect |
| --- | --- | --- |
| 269 | 241 | highlight ramp added to the colour, indexed by surface and light; values 1 and 3 to 5 also need a run time flag |
| 271 | 242 | multiplying ramp, not converted |
| 274 | 240 | lit program with a normal map (PPU 0x566f3c) |

A slot without its enable byte holds a stale value.

`uv0` adds channels 7 and minus 8 to the mesh UVs, `uv1` channels 9 and minus
10 (PPU 0x57c120). Byte 32 is not a lighting flag: it selects the programs that
fade against the depth buffer, over the distance given in the depth fade section
above. The programs above do not light the particles; the lit
variant used for alpha blended matter stands in for the console's colour tint.
Meshes with a highlight or a normal map use the `gloss` variant.

## Node origins and boxes

The source places emitters, not editor nodes. The converter puts each `Effect`
node in the middle of its layers. A layer keeps its emitter position, except
for meshes authored away from it (puddles and water): their node moves onto the
geometry and the `pivot` uniform compensates, so the drawing does not change.
Each layer has a visibility box computed from the emitter ranges, the
travel and gravity tracks and the drawn geometry. Godot reads it both for
culling and for the editor selection box. Point sprite layers cover their whole
placement group because the camera carries them.

## Point sprites (effect 1542)

Type 4 nodes are drawn by 0x57dad0 as GCM points with point sprites. The vertex
program sets the size from the size channel (a diameter in cm) times the
projection scale over the depth, clamped between 1 pixel and byte 231 (20 on the
720 line screen). They are small purple glints, not a sky.

Inferred: the sequence lives in camera space. Its transform is 3 m behind the eye
and its emitter throws points 8 m forward in a narrow sector, which only makes a
visible cloud, about 5 m ahead, in that space. The code that attaches the
sequence to the camera has not been read.

## Water

`_hit` triangles whose first flag word has bit `0x40000000` are a water surface,
not a floor: the collision export skips them. The converter turns them into an
`Area3D` which plays a footstep sequence under the toe bones of any character in
it (the lowest rest bone of each side, since the extracted bones are numbered).

`KB/effect/footEffect` (in `static.pak`) gives the sequence as
`table[actor][motion][surface]` (PPU 0x53ce88), with 50 motions per actor.
Surfaces 6 and 7 are tar (effects 48 and 49). The water ripples are on motions
40 and 41. The export uses effect 146: hero, motion 40, surface 0. The motion
and surface the console picks on this basin are inferred.

`KbWaterModel` (also in `static.pak`) draws two normal maps over the same UVs,
each with its own `uvOffset`, plus an environment picture and the screen behind.
The scroll speeds, wave depth, refraction and reflection mix in
`majin_water.gdshader` are chosen by eye. The character ripple simulation
(`filterKbWaterSpot`) is not converted.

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
are all born with the parent, or at its death, shares the seed, the schedule and the
visibility box of the parent emitter and replays its birth. At a death it starts where
the parent ended: the ceiling drops (1828) splash on the water this way. Children
emitted over the life of a parent are skipped. The
random negation of mesh rotations was not decoded and is not applied. The tar
has not been compared with a game capture.

The converter bakes six RGBAH texels per tick. Each layer is a `GPUParticles3D`:
`map_particles.gdshader` gives birth to the particles and moves them in world space,
`map_vfx.gdshader` draws them from `INSTANCE_CUSTOM`. Single looping meshes which never
move are plain `MeshInstance3D` nodes. `MultiMesh` is never used.

Byte 23 is the draw pass (PPU 0x5785f8) and becomes the material render
priority. Additive layers reproduce the sRGB sum of the console over black.
Alpha blended layers receive the Godot scene lights and light probes, with a
viewer facing normal, unless their sequence also has additive layers (fire).
Lighting is a choice for a relit scene, not behaviour read from the executable.

## Interpretation limits

The semantics above come from static reading of the code, checked against the
reference capture. They have not been compared with a running emulator.

- Inferred: 30 ticks per second, the spherical axis order, the velocity
  alignment of byte 86, flipbooks spread over the lifetime and the camera space
  of point sprites.
- Not converted: particles emitted over the life of other particles, texture
  wrap modes (bytes 248 to 253), bounce and collision, dynamics
  channels 2 to 7, type 17 logic, birth values of type 4,
  the velocity and emitter variants of the sprite builder, and area activation.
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
