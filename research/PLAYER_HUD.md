# Resident HUD

The local PS3 archives under `game_files/decompressed/KB/flash/package`
contain the Scaleform movie in `fgfx` and DDS textures in `fdds` and `fdds1`.
The SHA-256 of KB/flash/resident/resident_gage is
`d3da24eec6d99a5748cf83ef376a9b37e44c651e555ff06548e0f4f2068650e6`.
The CFX payload after byte 8 uses zlib. The 1280 × 720 stage advances at
30 fps. Tag 1001 gives logical bitmap sizes. The DDS dimensions alone
would distort the portraits.

Rebuild the texture with Godot 4.8 from the extractor root.

```sh
godot --headless --script tools/conversion/hud_atlas.gd -- "$PWD/game_files/decompressed/KB/flash/resident" "$PWD/output/hud_atlas.png"
```

The Godot project uses `player/hud_atlas.png`. The player scene owns
`HUD/Gauges`, a mouse-transparent Control on a CanvasLayer. The script
draws in logical stage units, preserving aspect ratio and right anchoring.

| Movie clip | Stage position | Runtime binding |
| --- | --- | --- |
| gage_heroset 0x46 | 239, 111.4 | chr1.health_ratio, hero_width |
| gage_majinset 0x42 | 266, 162 | majin_health, majin_width, power, stock |
| recover_berry 0x1c | 188.2, 91.3 | berries, negative hides it |
| majin_state 0x20 | 254.15, 192.9 | majin_status |
| clock 0x64 | 1146, 175 | clock_frame, night on frames 9 through 17 |
| jewely_all 0x89 | 153, 251 | blue_jewel and red_jewel, negative hides each |
| area_name 0x4e | 941.5, 90.9 | area_name |

The movie sets HP width to base width times health. Its delayed red track
shrinks by one stage pixel per frame when enabled. The port always enables
that effect on damage. Starting widths follow the authored timeline.
Stock slots use frames 5, 10 and 15. The native power gauge is distinct
from sprint stamina. Only hero health has a live gameplay source today.

The I36 DDS is flat dark teal. The bright fill and glow are approximated
using a [gameplay reference](https://images.launchbox-app.com/83781f8d-660a-4b0a-99b1-a6a0b2249a28.png).
The Godot theme supplies text. Flash blend modes, animated jewel sparkles,
area fades, HP shaking and DLC counters are outside this implementation.

Run `godot --headless --fixed-fps 60 --script res://validation/player_hud_test.gd`
from the Godot project to verify the bindings and damage trails.
