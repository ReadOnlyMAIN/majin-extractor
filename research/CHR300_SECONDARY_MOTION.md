# CHR300 secondary motion

Reproduce the report from the repository root with the local disc build.

```sh
python3 -m tools.research.chr300_tentacle_inspect output/research/motion-names/EBOOT.elf game_files/decompressed/KB/motionPackage/chr300/BigEndian/chr300 >output/research/chr300-tentacles.json
python3 -m unittest discover -s tests -p test_chr300_motion.py -v
```

## ModTentacle

PPU 0x4cd128 selects the 52-byte character record at VA 0xeacb28.
0x48cdb0 reads pieces 12–15 at 0xeab98c with stride 28. Each row has
five floats, a packed count and seven ID slots. Rates are degrees per
update before the speed multiplier. Distances use source centimeters.

| Bones | Phase rate | Amplitude | Amplitude increment | Phase increment | Roll rate |
|---|---:|---:|---:|---:|---:|
| 222–227 | -20 | 0.8 | 0.25 | 60 | 1.5 |
| 228–233 | -15 | 1 | 0.5 | 40 | -1 |
| 234–239 | -25 | 1 | 0.5 | 50 | 2.5 |
| 240–245 | -15 | 1 | 0.3 | 30 | -2 |

The high bit in 0x87 selects a virtual seventh point. 0x4f1154 copies
six matrices, extends the last along its normalized X basis and 0x4f0dc4
writes only six. The zero slot never drives bone 000. 0x48d1f4 duplicates
the last real length for the virtual tip. Whip allocation at 0x4cd284
is restricted to IDs 340–341 and does not apply to CHR300.

* 0x48cf60 initializes two phases from separate random draws modulo 360.
* 0x4f1438 checks the enable flag and updates the speed in steps of 0.05
  during transitions. The two targets are 0.5 and 1.3. The counter at +172
  sets +164 on update 60. Until then lengths are refreshed at 0x48d018.
* 0x4ef5d8–0x4ef700 saves the previous simulated position and interpolates
  toward the incoming matrix translation with weights 0.90, 0.72, 0.58,
  0.43, 0.28, 0.18, 0.16. The first six apply to every piece.
* 0x4ef748 clamps child distance to L only when squared distance exceeds
  L² + 2. The virtual point has zero squared threshold.
* 0x4ef87c–0x4f0190 adds a cumulative wave. For point i the local Y
  displacement is (amplitude + i × increment) × sin(phase + i × phase_step).
  Each point's own frame rotates about its X axis by the second phase. Each point
  receives its own displacement and all earlier ones in the chain.
  Stores at 0x4f0134, 0x4f0144 and 0x4f014c update the same position
  read at 0x4ef5f4 on the next tick. Retain the wave in this state.
* 0x4f0294 advances both phases by their rates times speed. 0x4f08b0
  aligns each X axis to the next displaced point using a shortest rotation.
  Ordinary pieces copy the preceding orientation to the last point.

## Motion package footer

At 0x301ec0 the engine applies the controls before the ModTentacle call
at 0x301ee0. 0x2b7218 finds the final slot, marks each destination at
joint +324 and converts 13 signed degree bytes to radians at +192…+240.
The remaining ff0000 is preserved. The roles of these 13 angles are open.

0x2b7788 dispatches [opcode, destination, signed gain, source list, FF].
Indices address the 336-byte skeleton array. Gain is multiplied by 0.1.
The actual function descriptors come from 0xe0aa40. All 15 records have
one source. The JSON lists indices and global IDs separately.

* 0 → 0x2bcb18 computes relative quaternions and calls SLERP at 0x71c684.
  A missing second source selects the identity quaternion at 0x2bce04.
* 1 → 0x2e9efc uses the relative X angle from 0x2e9f08 and rotates about X.
* 7 → 0x2e9eb4 uses source +88 minus +100 and rotates about Z.

The latter two share 0x2e9738, which builds the target reference frame
from its parent and angles +92/+96/+100, scales the source angle by the
gain and writes the matrix and local angles. No destination is in 222–245.
The first operation uses bone 011 as input, also the tentacle parent.

## Scripted Godot import

Follow the [Animation Lab workflow](../godot/animation_lab/README.md#ps3-modtentacle-import-godot-48)
to regenerate the original data from the disc archives and the matching ELF.
The importer resolves the character row for each requested ID and verifies
the ordered parent links against that character's motion skeleton. The
immediates at 0x48cf90 and 0x48cfd0 provide the phase modulus. The comparison
at 0x4f14d4 provides the number of updates during length initialization.

The export keeps the source poses and records the operations with baked=false.
The legacy unresolved_rig_controls count describes the baked pose only.
assign_materials.gd embeds the decoded data and per-clip exclusions in the
imported Skeleton3D. mod_tentacle.gd evaluates the supported single-source
controls relative to the imported rest pose, then updates each implicit
chain. It uses the decoded tar constructor rate and angle for UV motion.
The Fast switch selects the second speed and uses the original speed step.
The lab uses a seeded RNG, the clip clock and a fresh history after seeks.
The remaining uncertainties include console RNG state, exact in-game speed
triggers, helper rotation conventions and pose agreement with a console frame.

## CHR300 surface and effects

The PS3 character importer also reads kb_common.vpc and kb_common.vtg from
the vfx directory next to package. The CHR300 opaque pass keeps the original
base alpha test, chr300_n01, signed tangent basis and projected waterwave_n2.
Godot handles lighting, fog and reflections. The sphere lookups stay in the
source slot records. The optional leader armor uses the utility red channel
as a specular mask, an approximation. The default mesh wears ordinary armor.

In tar_chr300.mp4, between 5.95 and 10.45 seconds, temporal differences on
the chest and thigh recur at about 100 video frames, compared with about
132 frames for the armor. The 60 fps recording suggests 0.6 UV cycles per
second. This visual estimate overrides the constructor value only on CHR300.
Increasing V moves the projected wave downward at 18 cm/s on an upright
model. Skin UVs remain fixed. Roughness 0.23 is a visual fit.

The SME effect records associate common sequence 139 with bones 002, 230,
064, 066 and 110. Its texture list selects strand 70 and normal 132. The
66 RGBA keys provide the opacity envelope. Gravity, detachment, dimensions
and phase staggering are approximations based on the visible strands at
3.8 and 6.4 seconds. The detached tips still follow the source horizontally.

Enemy sequence 172 selects common texture 3. Its two 61-key color tracks
match the violet flare in the recording. The choice of sequence, sustained
loop, gain and socket offset are inferred. Helmet vertices use bone 220.
The large opening is on the character's left (+X in the rest pose).
