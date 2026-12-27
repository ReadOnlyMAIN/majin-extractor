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
unconnected. Event effects and animated props gim535 and gim649
are outside this conversion.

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

All three demos specify chr101 as model000. The default playable body is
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
