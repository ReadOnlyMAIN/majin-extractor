# Player locomotion in the PS3 build

Static reading of the PPU code and data. Nothing was measured on a running PS3.

```sh
python -m research.player_locomotion_probe --elf output/research/motion-names/EBOOT.elf --json /tmp/locomotion.json
```

The probe exports the per-motion records, stamina and constants. It accepts
only the ELF identified in [PLAYER_CONTROLS.md](PLAYER_CONTROLS.md). Distances
are centimetres. Times are frames at 30 FPS.

## Code map

| Address | Role |
| --- | --- |
| 0x2d004c | Stick reader, camera-relative angle and magnitude |
| 0x2d03c4 | Input buffer and motion requests |
| 0x2e4764, 0x2e5778 | Stick to turn, walk, run, sprint, stop |
| 0x2da778 | Buttons to jump, evade, attack, orders |
| 0x2bbd84 | Crouch start and end |
| 0x2c5d1c | Wall probe |
| 0xc18af0 | Heading and horizontal air speed |
| 0x2c71e8 | Ballistic integration and ground contact |
| 0x2f2700 | Per-frame state update |
| 0x2dbdf8, 0x2cc75c | Fall start, landing choice |
| 0x2d25dc | Per-motion control records |

## Movement

- Stick magnitudes below 9001 of 32767 are ignored. From 20000 the player
  runs, below it walks. A run never drops back to a walk before it stops.
- From rest, a direction 45 to 135 degrees away plays a quarter turn, beyond
  that a half turn. The stick can interrupt them from frames 8 and 5.
- While moving, the heading loses 80% of its error per frame. The reverse turn
  motion 38 is limited to the other character kind (+0x1a70 set, the companion).
- A wall within 80 cm (radius 30 plus 50) in the stick direction, faced within
  45 degrees, stops the run.
- Stamina is 1000 at every level. Sprint costs 3 per frame. Two return per
  frame outside run motions. At zero, motions 206, 134, 135, 136 play in order.
- Crouching is held. It has its own turns and no jump.
- With a lock, side and back evades use motions 16 to 18. Forward uses the
  ordinary roll 234.

## Air

| Motion | Vertical speed | Horizontal speed | Gravity |
| --- | --- | --- | --- |
| 19 standing jump | 36 | 10 while the stick is held | 3.267 |
| 22 running jump | 36 | 20 | 3.267 |
| 20 fall from an edge | 6.538 | 0.45 of ground speed + 4, at most 16 | 2.179 |

The position moves before the speed changes. The matching parabola therefore
starts at the stored speed plus half of gravity, 37.63 for a jump. This gives
a 217 cm peak and 23 frames of flight. In a running jump, steering outside the
front quadrant multiplies the horizontal speed by 0.4.

Landing depends on the height lost since takeoff. Above 1200 the player is
knocked down (51, then 33). Above 700 it plays 50, or 96 when running. Below,
it plays 21, 24, or 95 when running. Holding crouch lands in a crouch.

## Godot port

`player/player_controls.gd` implements these rules in seconds and metres.
Compare them with `validation/player_locomotion_test.gd`.

Differences and open points:

- The 0.3 m floor snap and 0.5 m probe height are Godot choices. The original
  step height comes from a runtime object and was not resolved.
- Locked evades use the displacement stored in their clips. Their ballistic
  records suggest a slightly different path.
- Keyboard input always runs because keys have no intermediate magnitude.
- Body lean in curves, carrying, ledges, ladders, tar and weapon-drawn
  motion variants are not ported.
- The original camera was not studied.
