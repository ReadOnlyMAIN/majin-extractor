# Player controls in the PS3 build and Godot 4.8

## Reproduction

Run from the extractor root with the local ELF and decompressed KB resources.

```sh
python -m research.player_dispatch_probe --elf output/research/motion-names/EBOOT.elf --json /tmp/dispatch.json
```

The verified ELF has SHA-256 `4545d083e43159c7d08e83a60e5b342993de79547da5a602aabb18ba809c1f80`.
See [PPU motion selection](PLAYER_MOTION_SELECTION_FINDINGS.md) for instruction
guards, package indexing and the alternate first table. Read big-endian
halfwords at the addresses below. Subtract two from each engine number to
obtain the zero-based physical slot. Match named payloads in chr100 only.

| PPU table | Logical IDs | Motions used |
| --- | --- | --- |
| 0xeab060, indexed from 1 | 7–10, 15–18 | Locked movement and evasion, forward, left, back, right |
| 0xeab060 | 19, 21, 22 | jump_a_02, jump_a_04, jump_b_02 |
| 0xeab060 | 71, 72, 75, 77 | cro_start, cro_end_l, cro_move_f_l, cro_move_f_r |
| 0xeab120, indexed from 100 | 129, 132 | throw_at_01, throw_at_03 |
| 0xeab120 | 234, 305, 402 | avoid, cro_avoid_f, at_d |

PPU case 13 at 0x2d3ba0 reads the chain pointers at 0xeb1d40. Selector 2
contains at_a_01, at_a_02, at_a_03 in order. The controller uses this chain.
The selector depends on context in the executable. The tables establish clip
availability and order. The input-to-state conditions remain partly inferred.

## Controls

The UTF-16BE tutorial records in `game_files/decompressed/KB/conf/kb_text_fr`
provide the icon numbers. Physical buttons were cross-checked against the
[PS3 manual](https://www.notice-facile.com/en/manual/414215/sony%2Bmajin-and-the-forsaken-kingdom-ps3).
Keyboard bindings are project choices. Movement uses physical WASD positions.

| Icon | Gamepad | Keyboard or mouse | Behavior |
| --- | --- | --- | --- |
| 11, 10, 16 | Left stick, right stick, R3 | WASD, mouse, X | Move, orbit, reset |
| 0 | Cross | Space | Jump |
| 1 | Circle | Shift | Request interaction on press, sprint while moving |
| 2 | Square | J or left click | Attack, queue next hit |
| 2 + 0 | Square + Cross | J + Space | Thrust (at_d inferred from 3.23 m forward motion) |
| 3 | Triangle | K | Evade, including low and locked variants |
| 4 | L1 | Q | Hold for the throw stance: aim, side steps, Square throws |
| 4 + 6 | L1 + R1 | Q + R | Lock on the nearest node in lock_targets |
| 5 | L2 | C | Hold to crouch and sneak |
| 6 | R1 | R | Power selection |
| 7 | R2 | F | Companion orders, takes priority over powers |

The throw stance, the L1 + R1 lock and Square throwing come from the tutorial
records and the controller diagram. The details are interpretations of the
motion names, not decoded behaviour: facing the camera or the locked target,
the eight aim steps, and a locked side or back jump turning into an evasion.
| 8, 9 | Start, Select | Escape, M | Request pause or map |

The companion, interaction, power and menu requests use the controller's
`action_requested` signal. The test map has no gameplay receivers for them.
The stone and wind contexts share an input. Their resolution, projectiles,
damage, enemy AI and contextual traversal require gameplay systems outside
the controller. Jump, sprint, recovery and movement timing come from
[PLAYER_LOCOMOTION.md](PLAYER_LOCOMOTION.md). Capsule height is an approximation. The horizontal evasion distances
come from the rig (about 4.24 m standing and 3.06 m low).

## Validation

From the Godot project root, run the following command using Godot 4.8.

```sh
godot --headless --fixed-fps 60 --script res://validation/player_controls_test.gd
```

The test uses the player scene with a plane, low ceiling and temporary target.
The dummy renderer reported a null material during teardown with both the
original and updated player scene. The gameplay map loaded cleanly in a
separate headless smoke test. Physical gamepads and browser exports remain
untested.
