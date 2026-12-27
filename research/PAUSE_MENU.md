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
- The focused bar has a light overlay pulsing with a period of about 1.67 s.
- The quit confirmation defaults to "No" and leaves the root visible behind.
- The controller screen shows only the "Back" prompt.
- Sound keeps playing while the menu is open.

## Differences in the Godot build

- Settings reuse the title menu's screen instead of the PS3 sub-screens. The
  benchmark and the pack downloads are only available from the title screen.
- The hero and Majin tabs are drawn but inactive.
- The controller layout keeps the original captions (L1 throws, L1 + R1 locks
  on). The current Godot bindings differ: L1 locks on and R1 + attack throws.
- The water backdrop is a shader over the paused scene, not the PS3 effect.
- The conversion is specific to these movies and does not run ActionScript.
