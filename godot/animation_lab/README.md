# Animation Lab

Copy this directory to `res://animation_lab/` and open
`res://animation_lab/animation_lab.tscn` with **F6**. The scene and its Control
nodes were authored and exercised through the Godot MCP in `majin-godot`.
The reusable custom theme is `theme.tres`.

The viewer recursively discovers imported `.glb` scenes under
`res://original_files/decoded/chara/`. The root node exposes
`characters_directory` and `initial_character` in the Inspector. `chr300` is
the initial example when present; other projects fall back to their first GLB.
An idle/boredom clip is preferred when available. Newly exported characters
appear after the editor imports them and **Refresh characters** is
pressed (restart the running scene after reimporting an already loaded GLB).

Controls are saved nodes, editable in the scene tree:

- Character dropdown, animation name filter and selectable clip list.
- Play/pause, restart, timeline scrubbing, frame/time display and playback rate.
- Loop, skeleton overlay and camera follow switches.
- Camera framing, right-drag orbit and mouse-wheel zoom.

Camera follow is **off by default**. A fixed camera lets source root motion
move the character through the scene; enabling **Follow** follows the animated
root bone. Neither mode edits the animation or removes its root motion.
The skeleton overlay follows the visible body's rig and updates after its
cloth and spring modifiers, including when switching costume or render mode.
The scene loads
Godot's normal imported PackedScenes, including their material post-import
settings, rather than decoding the GLB separately at runtime.

Export another character from the extractor repository:

```sh
python3 tools/conversion/export_folder_to_godot.py \
  game_files/decompressed/KB/chara/chr301 \
  --godot-project /path/to/majin-godot --animations all --ik bake
```

Keep the generated `.glb.import` and `.motion.json` alongside each GLB. For
native Godot materials, install `res://majin_utility/` and select
`res://majin_utility/assign_materials.gd` as the GLB's import script, then
reimport. IK is already baked into the animation tracks; the viewer does not
add another IK solver. Secondary rig controls remain subject to the decoder's
documented limitations.

When exporting into a Godot project, its saved default scene import preset is
applied unchanged. The `majin-godot` preset discards embedded GLB images and
assigns the exported `textures/` resources through the material import script,
avoiding duplicate extracted PNGs beside the GLB.

## Validation on 2026-10-27

Six characters were exported into the user's `majin-godot` project and switched,
paused and scrubbed through their actual UI signals in Godot 4.8-dev7:

| Character | Animations | Bones |
| --- | ---: | ---: |
| chr100 | 477 | 146 |
| chr200 | 369 | 193 |
| chr300 | 150 | 62 |
| chr301 | 140 | 81 |
| chr370 | 38 | 58 |
| chr540 | 83 | 207 |

The filter returned four `walk` matches for chr301, zero for a nonexistent
name, and all 140 clips when cleared. Skeleton overlay drawing, end-of-clip
pause with looping off and the camera modes were checked in the running game:
camera displacement was zero with follow off and 0.52065 m with follow on for
the sampled walking pose. The final run produced no game errors. These are
viewer checks, not proof of fidelity for every source animation.

The picker lists **chr1 — Tepeu** and **chr2 — Teotl (Majin)** once each.
The labels use the French PS3 text in `KB/conf/kb_text_fr` and the player
costume and companion ability evidence described in
[the player audit](../../research/PLAYER_ANIMATION_AVAILABILITY.md).
Scene paths and animation identifiers are unchanged. Select a character to
change body variants. The chr72x and chr74x accessories belong to chr1.
Partial imports without the corresponding assembled scene still list its parts.
Hand equipment (chr9xx) appears only in the equipment panel. ResourceLoader
resolves the original scene names inside exported packs.
The right panel provides **Body costume**, **Head accessory**,
**Bracelets**, and a **Cinematic rendering** switch enabled by default.

The switch loads the complete cinematic or gameplay body for the same costume.
Gameplay retains that model's own tar geometry. The hidden chr100 animation
master remains active, preserving playback time, equipment and health across
switches. There are eleven body choices and ten models per accessory category,
plus None. Each bracelet half follows its own forearm.

Health and the expandable **Darkness appearance** controls are visible only in
gameplay mode. They provide edge softness, reflections, normals, color, flow,
coverage-mask display and reset. Flow defaults to .1 and the original global tar
textures load automatically. Reset preserves equipment and health. The panel
scrolls on smaller windows. Other compatible characters show only hand equipment.

Named clips are shown by default. **Show unnamed segments** reveals unnamed
physical segments with stable source IDs in tooltips. chr1 retains 391 named
clips/aliases and 86 unnamed segments (477 total). Exact motion/cloth and source
health-curve limits remain documented in the research findings.

`tools/validation/player_render_modes.gd` checks all 22 body/mode combinations,
20 accessories, texture availability and animation preservation in the imported
project. `research/PLAYER_MODEL_USAGE.md` explains the original family selection.

## chr100 upscaled texture pack

**Upscaled textures ×4 (chr100)** switches the displayed instance between
original textures and `res://original_files/decoded/chara/chr100/textures_upscaled/`.
Select chr1 and switch to the chr100 gameplay body to use it.
Other costumes retain their own textures. The selection survives character,
equipment and render-mode changes; playback is not restarted.

The installed pack contains all 14 original PNG names at four times their
original width and height. c01 (skin/hair) and c02 (clothing/equipment) use
AI-enhanced color atlases, resized to 8192 × 4096; the AI output itself was
1774 × 887, so the saved 8K dimensions do not imply native 8K generated detail.
c03 and the reflection and utility maps use faithful Lanczos resizing.
The four normal maps use AI smoothing followed by Lanczos resizing and
linear RGB vector normalization: n01/n02 are 4096 × 4096, n03/n04 are
2048 × 2048. Their AI sources were 1254 × 1254; final dimensions do not
imply native generated detail at that resolution. Original alpha, import
settings and the DirectX Y convention are retained. The earlier Lanczos-only
normals are backed up in `textures_upscaled/.normals_before_ai/`.
The color atlas alpha channels and all texture import settings come from
the originals. Imported materials are duplicated per instance before texture replacement.
Disabling the pack restores the original texture resources and retains live
shader adjustments such as darkness/health.

AI prompt (built-in imagegen; one call per atlas): faithful UV-atlas remaster;
preserve normalized island coordinates, silhouettes, orientation, colors,
shading and character identity; enhance skin pores, hair and beard for c01,
and cloth weave, stitching, leather and metal for c02; no new motifs,
rearrangement, crop, labels or lighting changes. Generated detail can differ
from the source; use the toggle to compare on the model.

Normal-map AI prompt (built-in imagegen, one edit per n01–n04): smooth pixel
blocks, stair-stepping, compression and speckled noise; preserve UV coordinates,
island placement, seams, feature locations and normal directions; retain the
DirectX RGB convention without a green-channel flip; reconstruct continuous
existing strands and folds; no new motifs, material colors or rendered lighting.
`build_texture_pack.gd.generate_normals()` accepts a `normal_sources` dictionary
mapping original PNG names to generated input paths and normalizes the output
on a worker thread. AI edits may alter fine relief and require on-model review.

## Hand equipment

The right panel exposes **Right hand weapon** and **Left hand accessory**,
with **None** to remove an item. Select the wearer first, then choose an
imported `chr9xx` item in the hand dropdown. The user's confirmed
compatibility table is stored in `hand_equipment.gd`:

| Character | Right hand | Left hand |
| --- | --- | --- |
| chr1 (including individual body variants) | chr900, chr980, chr990–992 (DLC placeholders) | chr905 |
| chr300 | chr910 | none |
| chr301 | chr910 | chr920 |
| chr302 | chr911 | chr921 |
| chr303 | chr912 | chr922 |
| chr330–332 | chr950, chr951, chr952 | chr940, chr941, chr942 |
| chr580 | chr960 | none |
| chr590 | chr970 | chr970 |

All slots start empty. **None** removes the item from the selected hand.
The chr1, chr33x, chr580 and chr590 rows are exclusive to their respective
groups. Each chr590 hand can hold a separate chr970 at the same time.
Unmapped rigs with authored grips can preview the remaining candidates.
Their panel marks compatibility as unconfirmed.

For chr590, select **chr970 (stowed)** independently in either hand menu
to carry the weapon at the hip. Select **chr970** to draw the same instance.
The right hand switches between bone_250 and bone_253, the left between
bone_251 and bone_252. Both hip anchors follow the pelvis (bone_004).
The user confirmed their purpose. The side assignment matches the rest pose
and the nearest hand positions in the chanbara clips. Changes are manual.

The controller uses the authored model origin without recentering or rescaling.
Right-hand items follow the authored palm grip `bone_250`, a child of hand 45
(arm chain 41 → 43 → 45); left-hand items follow `bone_251`, a child of hand 15
(11 → 13 → 15). These grip transforms contain both the palm offset and orientation;
attaching directly to the wrist bones 45/15 loses that information. Attachments follow the visible body's skeleton after
pose updates, including scrubbing, costume changes and cinematic/gameplay switches.
Switching equipment does not restart the character animation. Changing character
removes equipment. The controller stays outside the character tree, so equipment
meshes do not interfere with skeleton selection or texture replacement.

Imported all 19 available chr3 packages into the user's project. The 14 additions
are chr310, chr312, chr314, chr320, chr321, chr330, chr331, chr332, chr340, chr341,
chr350, chr360, chr361 and chr380. They retain their source animations and use
the project's saved import preset. The running Lab is left on chr310 for review.

MCP validation: exact lists and rejection of forbidden equipment on chr1,
chr100 and chr300–303; no chr1-exclusive items exposed on other chr3; all 19 chr3
models load with their exported materials (2,346 animation entries). Grip
transforms match at three clip times on chr300–303 and for all five chr1
right-hand items across eleven costumes in both rendering modes (110 cases).
The final run has no game errors. These checks validate attachment to the authored
grip frames, not every source animation's fidelity.

## PS3 ModTentacle import (Godot 4.8)

From the extractor root, with Pillow installed, run

```sh
python3 -m tools.conversion.import_ps3_characters 300 301 303 370 \
  --packages game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/package \
  --elf output/research/motion-names/EBOOT.elf \
  --project output/ps3-lab --godot /path/to/godot
```

Open `output/ps3-lab/project.godot` and press F5. Point `--project` at an
existing Godot project to update the selected characters, shared tar textures
and utility scripts. Existing custom labs keep their UI. Open their Animation
Lab with F6 and select the desired character. The modifier belongs to the
imported skeleton and follows AnimationPlayer even outside the lab.

Each run reads the selected chr*.pak archives and static.pak directly.
Supply the local big-endian ELF matching the build in
[the analysis](../../research/CHR300_SECONDARY_MOTION.md). The extractor
checks its SHA-256, follows the character table, validates the bone hierarchy
and resolves the control opcodes. The .motion.json report records archive and
ELF hashes, source resource paths, addresses, chains and signed controls.
tar_globals/bindings.json records the static archive and texture hashes.
The generated GLB, materials and sidecars are installed after conversion.
Godot imports textures before scenes. The final headless check loads each
PackedScene, plays a clip and verifies secondary motion and pause.

The standalone viewer offers Tentacles, Fast and Flow. Fast selects the
second speed target. The original gameplay triggers and RNG state are
unavailable, so playback starts at the first speed with a deterministic
seed. Waves and tar flow use elapsed skeleton time independently of clip
playback. Pause freezes the base pose. Changing playback speed leaves the
waves at their own speed. Seeking, restarting or switching clips clears
interpolated positions while keeping the wave and UV phases. The solver
uses fixed steps at the source sampling rate. Root tracks drive the chain. Explicit tracks on
downstream bones or helper rotations take priority over procedural motion. Unknown operations remain in the report.
