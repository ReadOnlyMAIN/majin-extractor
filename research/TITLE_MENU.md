# PS3 title menu reference

Local reference `game_files/references/main_menu.mp4` (20.95 s, 60 fps, French).
The recording starts during the title loop. It does not show the initial logo
reveal or a complete music loop.

## Reproduction

Run from the extractor root with Pillow and FFmpeg (MSF decoder and libvorbis).

```sh
python tools/conversion/title_menu.py game_files/decompressed/KB/flash/title output/title
python tools/conversion/title_motion.py game_files/decompressed/KB/flash/title output/title/motion
python tools/conversion/title_audio.py game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/sound output/title/audio
python tools/extraction/pak_extractor.py game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/flash/package/saveloadfgfx.pak --out output/menu_research/flash
```

The animated Godot scene expects the motion directory at
`res://main_menu/motion`. The main menu uses logo.png, copyright.png and
the audio folder. The static forest.png is only a comparison render.

## Motion

The 1280 × 720 CFX stage advances at 30 fps. The 200-frame root timeline
does not determine the length of every child. Local placement matrices and
alpha multipliers are shared across repeated instances. The Godot player
samples 77 tracks on 132 nodes. Clip 117 flaps its wings every 11 frames.
Clips 118, 119 and 120 carry those butterflies on 61, 55 and 85-frame paths.
Clip 179 contains 330 visible frames followed by a gap and a final placement
in a 1285-frame cycle. Clip 190 moves fog over 200 frames.

This is a movie-specific conversion. It approximates blends, masks and
mirrored fog, skips the solid black overlay and does not execute ActionScript.
The logo, prompt pulse and page fades are controlled separately in Godot.
The long bird loop and music loop exceed the recording duration.

## Sound matches

Compared 30 GTD streams against the recording using 12 kHz mono log spectra
(100 ms windows, 20 ms hop). BGM062 in eb55c234.gtd aligns at 2.36, 12.36
and 19.36 s for video windows starting at 0, 10 and 17 s. Normalized scores
were 0.784, 0.645 and 0.803. Music continues across both page changes.
The stereo downmix uses FFmpeg. The estimated 54.373 s loop start uses
the MSF byte offset 0x7d5b60, 6 channels, 28 samples per 16 bytes per
channel and 44069 Hz. It still needs an in-game loop comparison.

Whitened waveform correlation against 255 resident.ged MSFC streams yielded
the following offsets for this build. Gains and stereo channel order are estimates.

| Video seconds | Event | Decimal MSFC offset |
| --- | --- | --- |
| 8.567 | START | 573568 and 607360 |
| 13.869 and 14.637 | Move selection | 662656 |
| 16.301 | Back | 668800 |

The candidate pair 826496 and 850048 at 9.01 s did not survive a local
waveform check. Leave it out of playback.

## Post-START interface

At 9.5 s the frame is black. At 10–10.5 s three slots fade in. The second
slot has an empty preview at 14 s. The first is selected again by 15 s.
The screen fades through black at 17 s and the title returns by 18 s.
The remake presents New Game, Continue, Options and Quit. Bonus is a footer action.

The save selector has three separate Scaleform files in saveloadfgfx.pak.
The 69 DDS resources split into 6 frame pieces, 46 pictures and 17 interface
textures. The picture movie exposes setPictureData and removePictureData.
Continue stays disabled until the project has a save provider.

Run `python tools/conversion/menu_interface.py --out PATH` with PATH pointing
to the Godot main_menu/interface directory. The source is the decompressed
KB/flash tree. No reference frame or recorded player data is used at runtime.

The texture_bg wrapper stores big-endian dimensions at offset 128 and BC1
blocks at 136. Water motion and particles are Godot approximations. The
option_option CFX shapes 4 and 0x18 use mirrored 256 px caps and a one-pixel
fill stretched to 530 px at 1280x720. Shape 4 stacks I2 above I3. Shape
0x18 stacks I16 below I17. The raw DDS files look incomplete in isolation.
The converter keeps a single center pixel for NinePatchRect in both states.
The gauge uses 64 px caps. The menu omits the in-game tab selector.

The settings file is user://menu_settings.cfg. Display preferences and voice
volume are stored for future gameplay systems. Camera inversion affects the
right stick. Music and effect levels are applied to the menu players.

## Background effects

Run `python tools/conversion/menu_effects.py --out PATH` with PATH pointing
to the Godot main_menu/effects directory. The common VFX bank contains 382
sequence entries and 261 distinct texture definitions. Offset fields are
big-endian. The PS3 wrapper is 128 bytes long. The ps3m directory points
to psb and ptp. Parallel indices join the effect IDs to ddp texture lists.
Each 12-byte entry holds a texture ID, codec, width, height and payload
offset relative to the ps3v texture region. A high bit marks a reference
to an existing texture. The bank stores BC1 and BC3 blocks.

| Bank ID | Godot resource | Interpretation |
| --- | --- | --- |
| 1094 | reflections.png | Alpha channel with curved highlights |
| 1008 | distortion.png | Red and green displacement channels |
| 1012 | dust.png | Small blue flecks |
| 143 | ripple.png | Faint concentric rings in alpha |

Effects 1635 through 1639 reference the first three together. The fourth
belongs to a different group and is an artistic addition. The association
of these effects with the menu at runtime is unconfirmed.

In main_menu_background.mp4, at 640x360 and 6 samples/s from second 2,
cross-correlation of the changing red channel in the top 120 rows, masking
the preview and title, peaked near (+14, -16) px over half a second with
a secondary peak near (-16, +15). The shader scrolls two reflection layers
along opposing diagonals at about 0.12 screen heights/s. The stronger glint
near (109, 137) at second 5 rises to (109, 98) at second 6. The glints and
motes use screen space falloff near the sides and bottom. Timing, opacity,
ring expansion and the emitter settings are reconstructed in Godot.
