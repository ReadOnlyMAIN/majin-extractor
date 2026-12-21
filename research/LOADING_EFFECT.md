# PS3 loading effect

Run from the extractor root with Pillow. Supply the original local game archives.

```sh
python -m tools.conversion.vpc game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/vfx/kb_common.vpc --out output/vpc
python tools/extraction/pak_extractor.py game_files/decompressed/KB/flash/package/fgfx --out output/loading-source
python tools/extraction/pak_extractor.py game_files/decompressed/KB/flash/package/fdds --out output/loading-source
python -m tools.conversion.loading_motion output/loading-source/KB/flash/resident output/loading output/vpc/1620.json
python -m unittest tests.test_vpc tests.test_menu_effects
```

The VPC command accepts repeated `--effect ID` filters. It exports one
version-1 JSON document per sequence. The loading converter compiles four
tracks into `effect.tscn`, the flower into `motion.tscn` and writes the
textures and playback script beside them. These files belong in
`res://loading/` alongside the existing loading screen. The flower uses
`res://main_menu/motion/title_motion.gd`. JSON and source banks stay out of builds.

## Evidence and limits

The common VPC contains 382 sequences. The PSB directory uses big-endian
12-byte entries from PSB + 12. The last word points to SQB relative to PSB.
SQB + 8 is the byte size. The seven offsets at +0x88 include node and
shape tables, sample pool (+0x9c) and record end (+0xa0). Preserve null
shape slots because particle references are positional. JSON keeps raw
node and shape bytes and the sample pool for undecoded layouts.

For 352-byte type-5 records, +0xe4 selects a shape. The quad's byte 4
selects a texture in the effect's DDP list. UV rectangles use normalized
origin and extent. The controller at +0x138 references the sample pool
in four-byte words. Supported keys contain RGBA bytes and optionally two
big-endian half floats. The second float can be zero. Unknown curve
formats return null. The duration at +0x5a excludes the last endpoint.

| SQB | Halo RGB | Anchor |
| --- | --- | --- |
| 1620 | 255, 170, 0 | 1120, 110 |
| 1657 | 0, 169, 255 | 1120, 110 |
| 1658 | 255, 85, 0 | 1120, 110 |

The gold variant matches the flower color and emitter placement in
`map513_render.mp4` at 62 seconds. The runtime dispatch ID is unverified.
Nodes 13–15 reference dust (1012), motes (1057) and glints (1050).
Node 17 references the halo (1042). The diamond quad gives the glint
its diagonal orientation. Node 12 is anchored at (1120, 100).

The player interprets the 10–50 pair as the halo loop and the 2.5
motion field as horizontal speed at 30 Hz (112.5 px/s at 1080p,
approximately 120 in the recording). Radius, angular spread and scale
semantics are inferred. Sprite counts, phases, registration against the
flower, brightness, additive blending and filter compensation are fitted.
The original random generator, blend flag meanings and emission schedule
remain unknown. The other SQB nodes are retained in JSON only.
