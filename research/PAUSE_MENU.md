# PS3 in-game pause menu reference

Local reference `game_files/references/option_menu.mp4` (40 s, 1920 x 1080,
French). It shows the Options tab of the pause menu: the root list, the four
sub-screens and the quit confirmation. Screen coordinates below are on the
1280 x 720 Scaleform stage (video pixels divided by 1.5).

## Sources

The movies `menu_menu`, `menu_help`, `option_option` and `option_help_Ps3`
come from `menufgfx.pak` and `optionfgfx.pak`. Their DDS textures are already
under `game_files/decompressed/KB/flash/{menu,option}`. The official captions
and their translations are in the `kb_text_*` tables. English, Russian,
Japanese and Korean captions were written for the Godot build.

## Reproduction

Run from the extractor root with Pillow.

```sh
for pak in menufgfx optionfgfx; do
  python tools/extraction/pak_extractor.py \
    game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/flash/package/$pak.pak \
    --out output/pause/flash
done
python tools/conversion/pause_menu.py --movies output/pause/flash/KB/flash --out output/pause/art
```

The Godot scenes expect the images in `res://pause_menu/art`. One image there,
`pause_touch.png`, is not from the PS3: it is the pause button of the touch
controls, generated to match their style.

## Observed behaviour

- The header keeps three tabs (hero, Majin, options) with the L2 and R2 rings.
- Root entries: controller settings, display settings, audio settings,
  controller layout, then "return to title screen" on its own line.
- In the first zone the hero and Majin medallions are empty.
- The focused bar has a light overlay pulsing with a period of about 1.67 s.
- The quit confirmation defaults to "No" and leaves the root visible behind.
- The controller screen shows only the "Back" prompt.
- Sound keeps playing while the menu is open.

## Water backdrop

`KB/shader/filterKbPause` in `static.pak` (technique `TKemumakiPause`) runs a
height field on a quarter-resolution grid, one step per 30 fps frame. The
parameters below are the defaults set by the EBOOT object constructor.

| Stage | Behaviour |
| --- | --- |
| Fade | 0 to 1 by 0.05 per frame, back by 0.075 |
| Drops | one random drop per step, depth 0.0075, radius 0.015 |
| Wave | speed 0.45, height decay 0.999, velocity decay 0.99 |
| Normals | slopes times 3, stored on 8 bits |
| Composite | refraction 0.1, water colour (0.33, 0.55, 0.6), specular power 14 |
| Caustics | threshold 0.2685 to 0.9999, gain 10, colour split (0.0025, 0.003) |

The port is `ripple_step.gdshader`, `ripple_surface.gdshader` and
`backdrop.gdshader`, driven by `water_backdrop.gd`. The light colour
(64, 192, 255) is used as floats, as in the original.

## Differences in the Godot build

- Root entries are resume, settings, controller layout and restart from the
  last checkpoint. Settings reuses the title menu's screen, which replaces the
  three PS3 sub-screens. The benchmark and the pack downloads are only
  available from the title screen.
- The hero and Majin tabs are drawn but inactive.
- The composite's depth cut (0.99) is not replicated. The captures show the
  hero tinted like the rest, which suggests it has no visible effect there.
- A faint glow is added along the bottom edge.
- The conversion is specific to these movies and does not run ActionScript.
