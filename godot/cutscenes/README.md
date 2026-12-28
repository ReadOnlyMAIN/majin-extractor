# Castle cutscenes

The PS3 KB/demo/demo_id records for map 513 identify 52900 (opening),
52300 (hiding), and 52000 (falling). Their 11, 8 and 33 shots share frame
counts across camera and character packages. The converter samples at 30 Hz
and uses the fourth camera curve as vertical field of view in degrees.

From the extractor root, set GODOT to a Godot 4.8 executable and PROJECT to
the absolute path of the imported Majin Godot project. Use a fresh staging
directory so old shot files cannot be included.

```sh
shots=$(mktemp -d)
python -m tools.conversion.map513_cutscenes "$shots"
mkdir -p "$PROJECT/cutscenes"
cp godot/cutscenes/*.gd "$PROJECT/cutscenes/"
mkdir -p "$PROJECT/dialogue"
cp godot/dialogue/*.gd "$PROJECT/dialogue/"
python -m tools.conversion.map513_audio "$shots/audio" "$PROJECT/language_packs"
"$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/conversion/bake_castle_audio.gd" -- "$shots/audio" "$PROJECT"
"$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/conversion/bake_cutscenes.gd" -- "$shots" "$PROJECT/cutscenes"
```

Attach castle_cutscenes.gd to a Node named Cutscenes after Player in
levels/castle_opening/castle_opening.tscn. The director inherits Map513's transform. Each new
sequence can reuse cutscene_player.gd with an AnimationLibrary containing
zero-padded shot names, Camera tracks and Actor0, Actor1, etc. in model order.
Connect finished before calling play. Both normal completion and skipping
apply the same gameplay transition.

```sh
"$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/validation/castle_cutscenes.gd"
```

The two approach zones are estimates. Hiding resumes at the last hero
placement. Falling returns to the approach point while the next map is
unconnected. Event effects and animated prop gim535 is
the floor that breaks in the fall.

## Timing and equipment

The baked length is the timestamp of the last key. Hold it for one frame
before the next cut. Including frame zero gives 1297, 875 and 2055 frames
at 30 Hz. Camera, actors and subtitles follow the same monotonic position
from the localized mix, corrected for output latency. The existing libraries
need no rebake.

Castle gameplay and the cinematic hero carry chr980 on bone_250. Each
chr300 carries chr910 on the same grip and uses its imported ModTentacle
with the director's shots. In demo52000_event the six records at frame
935 (shot 018) specify the attachment to chr300. Applying the translation
in weapon space after the ZYX rotation on Actor1 bone_002 reproduces the
hero grip at contact. Only the cinematic weapon transfers. The temporary
return to the castle approach still restores the equipped gameplay hero.

## Audio and casting

The opening and the fall also stage the rat, stored as the gimmick gim649
(mesh chr649). Export `KB/gimmick/gim649` and `gim535` like character
folders before opening the castle. All three demos specify chr101 as model000. The default playable body is
chr100. Each demo's sound table identifies one localized RTD mix. The
voices slider controls this entire stereo downmix. Localized resources live in
`language_packs/<locale>/cutscenes/`. The converter prefers extracted PS3
audio in `language_packs/<locale>/source/ps3/` and otherwise reads the
European package. Japanese requires `ja/source/ps3/rtd_jp/`. Keep a
`.gdignore` file in each source directory to exclude raw banks from builds.
The game ships with Japanese voices. Audio Settings selects the voice pack
independently of the interface. Missing or invalid packs fall back to Japanese.
The music and effects sliders control BGM001 and
the five looping MSF streams of m0513 respectively.

BGM001 matches map513_render.mp4 at a consistent music offset of 6.727 s.
The PS3 ADPCM loop starts at 25.31348 s. Music and ambience pause during
demos and resume after both skips and normal endings. Ambience levels are
estimates. The eight non-looping m0513 samples have no verified triggers
and are omitted.

## Voice downloads

The baker stores Ogg Vorbis packets in AudioStreamOggVorbis resources.
Only Japanese resources belong in the base export. Keep the generated
`.gdignore` markers at the root of all other locale folders.

```sh
"$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/conversion/pack_voices.gd" -- "$PWD/output/language-packs"
XDG_DATA_HOME=$(mktemp -d) "$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/validation/castle_languages.gd" -- "$PWD/output/language-packs"
```

Rebuild the shared download catalog after changing a pack. See
[hosting instructions](../../tools/texture_packs/hosting/README.md).

## Talking rats and breaking floor

`map0513/placer` places two objects of type 650 with numbers 19 and 12: the
in-game rat `gim650` running `gimmick/gim650/script/gim019` and `gim012`.
Those scripts name the lines `TEXT_animal_612..614` and `624..626`. The demo
game track names lines 609..611, which anchors the numbering in `kb_text_*`.
The captions are rows of the project's `localization/menu.csv`; English,
Russian, Japanese and Korean were written for the Godot build.

`map0513/gimmick` places the `gim535` floor at the bridge. `castle_rats.gd`
shows it outside the falling demo, which animates its own copy.

The rat has no motion sequence, so its segments are anonymous: 0 is used as
the idle and 2 while talking. The other effects of the scripts (system flags,
items) are not decoded.

The PS3 dialogue streams `sound/ps3/dig*_<locale>/*.gtd` store their track name
`voice_NNNN` in the header. Lines 612..614 are `voice_3012..3014` and 624..626
are `voice_3024..3026`. The number is not the one of the text line (`voice_0612`
is an enemy line): these six were matched by transcribing the streams.
`map513_audio.py` extracts them with the demo mixes, as `voice3012.res` etc. in
`language_packs/<locale>/cutscenes/`. Voice packs built before this lack them,
so those players hear the Japanese lines until the packs are rebuilt.

### Talking animals

`godot/dialogue/talking_animal.gd` is the reusable speech of an animal. Add it
as a child of the animal at mouth height and set `hero`, `lines` (translation
keys), `voices` (track names) and optionally the idle and talking animations.
It starts by itself within `trigger_radius`, never takes the controls or the
camera, plays from an `AudioStreamPlayer3D`, subtitles each line while its voice
plays and chains them. Beyond `stop_radius` it fades out over `fade_time`. A
speech cut off that way, or by a demo, is never said again while the level
stays loaded. A finished one repeats only after the hero has left that radius.
One animal speaks at a time. A line without a voice is shown for its reading time. Both distances are
estimates; the PS3 opens these talks with a button and pauses the game.

```sh
python -m tools.conversion.export_folder_to_godot game_files/decompressed/KB/gimmick/gim650 --godot-project "$PROJECT"
python -m tools.conversion.map513_rats "$shots/rats.json"
"$GODOT" --headless --path "$PROJECT" --script "$PWD/tools/conversion/bake_map513_rats.gd" -- "$shots/rats.json" "$PROJECT/cutscenes/rat_talk.res"
"$GODOT" --path "$PROJECT" --script "$PWD/tools/validation/castle_rats.gd"
```
