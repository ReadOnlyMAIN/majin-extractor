# CHR300 effects

Data of the sixteen sequences of `chr300`, read from `KB/effect/chr300`,
`kb_common.vpc` and `kb_enm300`. Durations are ticks (30 per second), rates are
particles per tick.

## Attachment table

256 slots, ten of them used. Joints are `bone_NNN`, offsets are in cm.

| Slot | Effect: joints (offset) | Field 099e254a |
| --- | --- | --- |
| 4 | 170: 0 (0, 0, 0) | 910 |
| 7 | 171: 0 (0, 0, 0) | 910 |
| 10 | 900: 220, 64, 65, 67 (0, -200, 0); 901: 2 (0, -200, 0) |  |
| 21 | 900: 210, 206, 217, 208 (0, -200, 0) |  |
| 30 | 239: 0 (0, 0, 0) |  |
| 33 | 71: 0 (0, 0, 0) |  |
| 36 | 139: 2, 230, 64, 66, 110 (0, -200, 0) |  |
| 47 | 321: 0 (0, 0, 0) |  |
| 50 | 71: 0 (0, 0, 0) |  |
| 53 | 1741: 0 (0, 0, 0) |  |

Field 099e254a is probably a sound number (not checked). Effects 172, 173, 210,
191, 192, 1085 and 240 are in the bank of the character without a table entry.

The table is a `resEffect` resource holding `datEffect` entries: the ids
`a6e758be` and `e5ac54e7` are the 32 bit FNV-1 hashes of these names. The
executable lists the members `_dataArray`, `_model`, `_effect` and `_bone` next to
them, but their hashes do not match the field ids, so no field is assigned a name
from this list.

## Nodes

| Type | Content | State |
| --- | --- | --- |
| 1 | transform | converted |
| 2 | emitter shape | converted |
| 4, 5, 6 | point, sprite and mesh particles | converted |
| 7 | 360 bytes, holds one number repeated at 144, 192, 276 and 304; perhaps a sound | not decoded, not converted |
| 10 | 28 byte header without children | not decoded, nothing to draw seen |
| 17 | 88 bytes, one number and a few floats; perhaps a camera shake | not decoded, not converted |

| Effect | Bank | Table slots | Particle layers | Converted | Emitted at parent death | Type 7 nodes | Type 17 nodes |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 71 | common | 33, 50 | 12 | 12 | 10, 14 | 1 | 0 |
| 139 | common | 36 | 1 | 1 | - | 0 | 0 |
| 900 | common | 10, 21 | 2 | 2 | - | 0 | 0 |
| 901 | common | 10 | 2 | 2 | - | 0 | 0 |
| 170 | enm300 | 4 | 2 | 2 | - | 2 | 0 |
| 171 | enm300 | 7 | 5 | 5 | - | 1 | 0 |
| 239 | enm300 | 30 | 17 | 17 | - | 0 | 1 |
| 172 | enm300 | - | 2 | 2 | - | 0 | 0 |
| 173 | enm300 | - | 6 | 6 | - | 1 | 0 |
| 210 | enm300 | - | 3 | 3 | - | 0 | 0 |
| 191 | enm300 | - | 7 | 7 | - | 3 | 1 |
| 192 | enm300 | - | 6 | 6 | 5, 10, 15 | 0 | 0 |
| 1741 | enm300 | 53 | 11 | 11 | - | 0 | 0 |
| 1085 | enm300 | - | 5 | 5 | - | 0 | 0 |
| 321 | enm300 | 47 | 16 | 16 | 4, 25, 29 | 5 | 1 |
| 240 | enm300 | - | 16 | 16 | - | 0 | 1 |

The death emissions have a zero rate and byte 65 set to 1, which ties them to the death
of their parent (PPU 0x560564). The node count is taken as the size of the burst.

## Particle parameters

| Effect | Node | Kind | Count | Duration + random | Rate | Speed | Blend byte | Looping |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 71 | 2 | sprite | 3 | 60 + 0 | 1 | 0 | 0 |  |
| 71 | 5 | sprite | 4 | 20 + 5 | 1 | 15 | 0 |  |
| 71 | 6 | sprite | 4 | 12 + 5 | 0.6 | 10 | 0 |  |
| 71 | 7 | sprite | 3 | 20 + 5 | 1 | 10 | 0 |  |
| 71 | 8 | sprite | 3 | 32 + 0 | 1 | 10 | 0 |  |
| 71 | 10 | sprite | 1 | 80 + 30 | 0 | 0 | 0 |  |
| 71 | 12 | sprite | 3 | 32 + 0 | 1 | 10 | 0 |  |
| 71 | 14 | sprite | 1 | 80 + 30 | 0 | 0 | 0 |  |
| 71 | 15 | sprite | 3 | 20 + 5 | 1 | 10 | 0 |  |
| 71 | 16 | sprite | 3 | 12 + 5 | 1 | 10 | 0 |  |
| 71 | 17 | sprite | 3 | 20 + 5 | 1 | 15 | 0 |  |
| 71 | 21 | mesh | 3 | 14 + 4 | 1 | 0 | 0 |  |
| 139 | 1 | mesh | 1 | 65 + 0 | 10 | 0 | 0 |  |
| 900 | 3 | mesh | 1 | 300 + 10 | 1 | 0 | 0 | yes |
| 900 | 5 | mesh | 1 | 15 + 5 | 0.03 | 0 | 0 |  |
| 901 | 3 | mesh | 1 | 300 + 10 | 1 | 0 | 0 | yes |
| 901 | 5 | mesh | 1 | 15 + 5 | 0.03 | 0 | 0 |  |
| 170 | 4 | sprite | 1 | 15 + 0 | 1 | 0 | 4 |  |
| 170 | 6 | mesh | 1 | 15 + 0 | 20 | 0 | 4 |  |
| 171 | 1 | mesh | 1 | 45 + 0 | 20 | 0 | 3 |  |
| 171 | 2 | mesh | 1 | 30 + 0 | 20 | 0 | 4 |  |
| 171 | 3 | mesh | 1 | 20 + 0 | 30 | 0 | 0 |  |
| 171 | 5 | sprite | 1 | 60 + 0 | 30 | 0 | 4 |  |
| 171 | 7 | sprite | 1 | 5 + 0 | 30 | 0 | 4 |  |
| 239 | 3 | sprite | 20 | 60 + 30 | 0.12 | 0 | 0 |  |
| 239 | 6 | sprite | 5 | 20 + 5 | 0.15 | 0 | 0 |  |
| 239 | 8 | sprite | 5 | 16 + 0 | 0.1 | 1 | 0 |  |
| 239 | 11 | sprite | 10 | 15 + 5 | 0.4 | 8 | 0 |  |
| 239 | 12 | sprite | 10 | 15 + 5 | 0.4 | 5 | 0 |  |
| 239 | 13 | sprite | 4 | 16 + 0 | 0.125 | 15 | 0 |  |
| 239 | 15 | mesh | 4 | 30 + 0 | 0.1 | 0 | 0 |  |
| 239 | 16 | sprite | 5 | 16 + 0 | 0.2 | 2 | 0 |  |
| 239 | 18 | mesh | 5 | 15 + 4 | 0.05 | 0 | 0 |  |
| 239 | 21 | mesh | 2 | 25 + 5 | 0.1 | 0 | 0 |  |
| 239 | 22 | sprite | 3 | 16 + 0 | 0.1 | 0.5 | 0 |  |
| 239 | 23 | sprite | 10 | 15 + 5 | 0.15 | 3 | 0 |  |
| 239 | 26 | sprite | 3 | 16 + 0 | 0.05 | 0.5 | 0 |  |
| 239 | 27 | sprite | 10 | 15 + 5 | 0.15 | 3 | 0 |  |
| 239 | 28 | mesh | 2 | 25 + 5 | 0.1 | 0 | 0 |  |
| 239 | 31 | sprite | 10 | 15 + 5 | 0.15 | 3 | 0 |  |
| 239 | 32 | mesh | 2 | 25 + 5 | 0.1 | 0 | 0 |  |
| 172 | 2 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 172 | 3 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 173 | 2 | sprite | 1 | 6 + 0 | 20 | 0 | 4 |  |
| 173 | 5 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 173 | 6 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 173 | 7 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 173 | 8 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 173 | 9 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 210 | 2 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 210 | 3 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 210 | 4 | sprite | 1 | 60 + 0 | 30 | 0 | 4 | yes |
| 191 | 3 | sprite | 2 | 45 + 20 | 0.015 | 0 | 0 |  |
| 191 | 8 | sprite | 3 | 60 + 10 | 0.125 | 0 | 0 |  |
| 191 | 11 | sprite | 2 | 50 + 10 | 0.075 | 0 | 0 |  |
| 191 | 12 | sprite | 1 | 50 + 20 | 0.125 | 0 | 0 |  |
| 191 | 18 | sprite | 1 | 40 + 20 | 0.04 | 0 | 0 |  |
| 191 | 22 | sprite | 2 | 50 + 10 | 0.075 | 0 | 0 |  |
| 191 | 23 | sprite | 1 | 50 + 20 | 0.125 | 0 | 0 |  |
| 192 | 3 | point | 1 | 15 + 0 | 0.03 | 0 | 0 |  |
| 192 | 5 | sprite | 1 | 40 + 20 | 0 | 0 | 0 |  |
| 192 | 8 | point | 1 | 15 + 0 | 0.03 | 0 | 0 |  |
| 192 | 10 | sprite | 1 | 40 + 20 | 0 | 0 | 0 |  |
| 192 | 13 | point | 1 | 15 + 0 | 0.03 | 0 | 0 |  |
| 192 | 15 | sprite | 1 | 40 + 20 | 0 | 0 | 0 |  |
| 1741 | 1 | mesh | 3 | 20 + 5 | 1 | 0 | 0 |  |
| 1741 | 2 | mesh | 1 | 15 + 5 | 10 | 0 | 4 |  |
| 1741 | 4 | mesh | 1 | 40 + 0 | 10 | 0 | 4 |  |
| 1741 | 7 | mesh | 5 | 25 + 10 | 5 | 0 | 0 |  |
| 1741 | 9 | sprite | 15 | 10 + 5 | 1.5 | 5 | 4 |  |
| 1741 | 11 | sprite | 1 | 30 + 0 | 10 | 0 | 0 |  |
| 1741 | 12 | sprite | 1 | 15 + 0 | 10 | 0 | 4 |  |
| 1741 | 14 | sprite | 1 | 20 + 0 | 10 | 0 | 4 |  |
| 1741 | 15 | sprite | 1 | 20 + 0 | 10 | 0 | 4 |  |
| 1741 | 16 | mesh | 1 | 20 + 0 | 5 | 0 | 0 |  |
| 1741 | 17 | sprite | 8 | 10 + 5 | 4 | 0 | 4 |  |
| 1085 | 3 | sprite | 2 | 10 + 0 | 0.125 | 1 | 4 |  |
| 1085 | 6 | sprite | 2 | 10 + 0 | 0.125 | 1 | 4 |  |
| 1085 | 9 | sprite | 2 | 10 + 0 | 0.125 | 1 | 4 |  |
| 1085 | 12 | sprite | 3 | 10 + 0 | 0.15 | 1 | 4 |  |
| 1085 | 15 | sprite | 3 | 10 + 0 | 0.15 | 1 | 4 |  |
| 321 | 2 | sprite | 12 | 24 + 0 | 0.6 | 3 | 0 |  |
| 321 | 4 | sprite | 1 | 100 + 30 | 0 | 0 | 0 |  |
| 321 | 5 | sprite | 15 | 15 + 5 | 1 | 10 | 0 |  |
| 321 | 6 | sprite | 20 | 15 + 5 | 1.5 | 10 | 0 |  |
| 321 | 7 | mesh | 3 | 12 + 3 | 2 | 0 | 0 |  |
| 321 | 9 | mesh | 6 | 12 + 3 | 1 | 0 | 0 |  |
| 321 | 13 | mesh | 5 | 12 + 3 | 1 | 0 | 0 |  |
| 321 | 14 | sprite | 12 | 16 + 5 | 0.2 | 1 | 0 |  |
| 321 | 15 | sprite | 5 | 16 + 0 | 1 | 10 | 0 |  |
| 321 | 18 | sprite | 13 | 15 + 5 | 1 | 10 | 0 |  |
| 321 | 19 | sprite | 12 | 15 + 5 | 1 | 10 | 0 |  |
| 321 | 21 | mesh | 3 | 15 + 4 | 0.5 | 0 | 0 |  |
| 321 | 23 | sprite | 4 | 32 + 0 | 1 | 5 | 0 |  |
| 321 | 25 | sprite | 1 | 100 + 30 | 0 | 0 | 0 |  |
| 321 | 27 | sprite | 4 | 32 + 0 | 0.5 | 5 | 0 |  |
| 321 | 29 | sprite | 1 | 100 + 30 | 0 | 0 | 0 |  |
| 240 | 3 | sprite | 10 | 30 + 20 | 0.075 | 5 | 3 |  |
| 240 | 5 | sprite | 8 | 16 + 0 | 0.125 | 5 | 0 |  |
| 240 | 6 | sprite | 15 | 32 + 0 | 0.15 | 5 | 0 |  |
| 240 | 8 | sprite | 10 | 20 + 5 | 0.15 | 3 | 4 |  |
| 240 | 11 | sprite | 10 | 30 + 20 | 0.075 | 5 | 3 |  |
| 240 | 12 | sprite | 15 | 20 + 5 | 0.6 | 3 | 0 |  |
| 240 | 13 | sprite | 8 | 16 + 0 | 0.1 | 5 | 0 |  |
| 240 | 15 | sprite | 15 | 32 + 0 | 0.25 | 5 | 0 |  |
| 240 | 16 | sprite | 10 | 25 + 5 | 0.1 | 5 | 4 |  |
| 240 | 18 | mesh | 3 | 30 + 5 | 0.1 | 0 | 4 |  |
| 240 | 21 | sprite | 10 | 20 + 5 | 0.3 | 1 | 0 |  |
| 240 | 22 | sprite | 5 | 32 + 0 | 0.075 | 3 | 0 |  |
| 240 | 25 | sprite | 10 | 20 + 5 | 0.3 | 1 | 0 |  |
| 240 | 26 | sprite | 5 | 32 + 0 | 0.075 | 3 | 0 |  |
| 240 | 29 | sprite | 5 | 32 + 0 | 0.075 | 3 | 0 |  |
| 240 | 32 | sprite | 10 | 20 + 5 | 0.3 | 1 | 0 |  |

The full animation tracks are written by
`python -m tools.conversion.character_vfx chr300 --out output/chr300-vfx`.

## Floor puddles

Established by the data:

- Slots 10 and 21 attach effects 900 and 901 to nine joints, offset (0, -200, 0).
- One instance holds one puddle mesh, alive 300 to 310 ticks, and small bubbles.
- In the tables of the nineteen `chr3` characters, the -200 offset only appears on
  the tar effects 139, 900, 901 and 902.

Ruled out in the data of the 169 effect banks: the puddle is not a child
emission. Its parent is a transform node, no mesh using model 26 or the tar
textures 68, 70, 78 and 132 descends from a particle node, and no node field was
found which names effect 900, 901 or 902.

Unknown: the meaning of the offset. A floor probe was considered, but effect 139,
the hanging strand, has the same offset. The two type 10 nodes of effects 900 to
902 are the only part of these effects which is not decoded.

Not decoded: the executable code which starts a slot, the floor placement and the
spacing of the trail. The animation event tracks (`qstm`) of `chr300` were listed;
no field naming a slot was identified in them.

## Observation in RPCS3

One visit to the Crystal Palace interior, with armoured shadow soldiers. A later
memory snapshot of the same scene shows that only the effect tables of `chr302`,
`chr303`, `chr331` and `chr341` are loaded: the soldiers are probably `chr302` or
`chr303`, and no `chr300` was observed. Captures are in
`output/research/rpcs3-tar/`.

- Three enemies standing still left no puddle under their feet.
- After a short walk toward the player, no trail of puddles was visible behind
  them, only small specks.
- Black strands hang from the enemies.
- Small puddles carrying clusters of bubbles were seen at the feet of the hero
  after they had been stuck in a large tar pool. A likely cause is tar dripping
  from the hero; this was not tested in isolation.
- The large pool was there before the enemies moved and it traps the hero.

### Memory snapshot

The RPCS3 GDB server (127.0.0.1:2345) reads guest memory. Connecting pauses the
emulation, the client has to stay connected, and continuing was not achieved.
Loaded effect sequences keep the file layout with offsets turned into addresses.
The structure of a running effect instance was not identified, so which effects
were active is unknown.
