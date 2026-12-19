# PS3 character materials and Godot 4.8 import audit

Snapshot of the local decompressed PS3 corpus and the connected majin-godot
project, 2026-12-18. The sample unit is a DDM asset, including equipment and
variants. Counts are not counts of distinct playable characters. The probes do
not modify the importer, generated assets or editor. No reference gameplay
frames were used.

## Reproduce

From the extractor root, set GODOT to a Godot 4.8 executable and PROJECT to
the imported project root. Use an existing editor import cache. The optional
orientation check needs NumPy and the optional atlas check needs Pillow.

```sh
"$GODOT" --headless --path "$PROJECT" \
  --script "$PWD/research/character_surface_probe.gd" > /tmp/character-surfaces.log
python3 research/character_material_probe.py --orientation \
  --atlas-root "$PROJECT/original_files/decoded/chara" \
  --godot-log /tmp/character-surfaces.log --json /tmp/character-records.json
python3 -m unittest discover -s tests -p 'test_character_material_probe.py'
```

The Python probe shares skeleton, geometry, motion discovery and the geometry
boundary with the exporter. Material boundaries are inferred independently.
The Godot probe uses [ResourceLoader.list_directory](https://docs.godotengine.org/en/4.8/classes/class_resourceloader.html#class-resourceloader-method-list-directory)
and [MeshInstance3D.get_active_material](https://docs.godotengine.org/en/4.8/classes/class_meshinstance3d.html#class-meshinstance3d-method-get-active-material)
on instantiated GLBs, before gameplay scripts change their appearance. Counts
include every surface regardless of visibility. This test does not render a
frame or inspect a PCK. A surface can be counted in several findings.

## After correction and reimport

The original baseline follows this section. Running the probes now measures
the corrected decoder and the current project.

- Character records retain four physical texture slots, 37 raw parameter
  words and the mode independently of the Phong candidate. Across 112 DDMs,
  all 366 keys agree with the structural probe. 354 parameter blocks are
  aligned, 12 all-zero rig blocks have no inferred Phong lobe. The legacy
  map parser is separate. Mode 4 is retained without a blend interpretation.
- 32 GLBs were regenerated, including chr580 and chr590. All previous 888
  animation names were retained across this set, plus 62 on those two new
  assets. Godot 4.8 loaded 95 GLBs and 842 surfaces. The 32 rebuilt models
  contain 563 surfaces, 348,752 triangles and 950 AnimationPlayer entries.
  Compare each CLIPS line with the corresponding GLB animation names.
  chr370 now has 2,922 triangles and chr540 has 36,551. Remaining count
  differences on chr136 and chr300 match the original variant consolidation.
- All 59 affected hair surfaces use the cutout shader. The exponent 1000
  gives GGX roughness 0.240281325 using the existing conversion. 35 atlas
  imports preserve alpha-test coverage in mipmaps at the Godot cutoff 0.5.
  Blended and tar atlases are excluded from this adjustment. See the
  [Godot 4.8 texture importer](https://docs.godotengine.org/en/4.8/classes/class_resourceimportertexture.html#class-resourceimportertexture-property-mipmaps-preserve-alpha-test-coverage).
- All matched base, normal and utility slots agree. chr720 now uses the
  negative binormal sign. chr970_e and chr980_e remain unbound as sphere
  lookups. The common shader still has 272 surfaces with a utility sample
  and no environment lookup. Restoring sampler bindings alone cannot recover
  the missing lighting equation. Character variants no longer go through
  the map detail-layer heuristic. Simultaneous leader surfaces are unresolved.

### Tar dispatch and preview

Run the instruction checks against the examined local executable.

```sh
python3 tools/research/tar_cpu_inspect.py output/research/motion-names/EBOOT.elf
python3 research/character_material_probe.py --motion chr370 71 100
```

The PPU routine reads the feature key at material +316 (0x96964), tests
0x00200000 (0x968bc) and checks an object flag at +616 (0x968c8).
In the ordinary non-progressive branch at 0x97098, it loads material +384,
computes a signed remainder modulo 3 and adds 1 or 4. The key precedes
the parameter area by eight bytes, giving (384 - 316 - 8) / 4 = 15.
Observed tar selectors are 0 and 1. The correspondence is also consistent
with the specular triplet at +348 and exponent at +364. The other branch
selects 0 or 7. The object flag is runtime state.

The exporter selects the non-progressive branch for standalone characters
and keeps the existing progression controller for player equipment. This is
a preview policy. Godot handles skinning, so passes 1/4 share fragment
variant 1 and 2/5 share variant 2. On chr540 the latter preserves the base
surface where a pure tar pass discarded it. Both body materials have word
15 equal to one. The two atlases have 6,300 and 2,955 zero-alpha samples
at triangle UV centroids respectively. An Animation Lab comparison through
the MCP confirmed the missing body with pass 0 and its recovery with pass 2.

The feature test at 0x43b708 gates the waterwave_n2 binding at 0x43b730.
Install the original globals in decoded/tar_globals before exporting
standalone models. Without the texture the exporter leaves the wave input
disabled. The Godot project uses one shared texture on 89 surfaces across
29 materials and 27 models. The controller for player equipment is unchanged.
The preview uses vertical UV scrolling at the constructor value 0.006 per
Godot shader second. In-game timing and overrides remain unverified.
[Godot TIME](https://docs.godotengine.org/en/4.8/tutorials/shaders/shader_reference/spatial_shader.html)
is affected by time scale, continues during pause and rolls over. This
surface effect does not establish a particle emitter or its parameters.

### Animation controls

For chr370, all 38 physical blocks use implicit local translation, rotation
and scale for bone IDs 71 through 100. That is 1,140 groups per component.
The MCP confirmed five chains of six bones without multi-key tracks in the
imported player. This rules out a loss of explicit local curves for those
bones during this conversion. A secondary solver or additional data remains
to be identified. No procedural substitute was added.

In the running Lab, enabling Show unnamed segments increased chr370 from
3 to 38 entries and chr301 from 110 to 140. chr301 also has ten unresolved
state records with zero storage span. No extra clip identity follows from
a repeated offset. A stationary gameplay view of chr370 with its lower
body visible would test the relative motion of the five chains.

## Original baseline before correction

## Material boundaries

Each of 112 DDMs admits exactly one chain starting with the big-endian
material count (largest referenced index plus one) and ending at the geometry
group. The reader requires counted ASCII strings with a terminal NUL. No
material name, file ID, mode, shader key or float range enters candidate
selection. All 366 names, offsets and ordered nonempty texture names agree
with the existing decoder.

| Bytes per record | Observation |
| --- | --- |
| 5 + name length | u32 length including NUL, then material name |
| 4 × (37 + texture name length) | Four counted strings, each followed by 32 bytes. Empty names still consume 37 bytes |
| 11 | Uninterpreted bytes |
| 9 | u8 mode, u32 feature key, u32 variant |
| 148 | Parameter area. The existing Phong candidate starts here in 333 cases |

Total **321 bytes plus the five string lengths excluding terminators**.
The 11 and 32 byte skips are a working partition, without claims about
field ownership. Slot occupancy in file order is 1111 × 131, 1110 × 86,
1011 × 76, 1000 × 37, 1010 × 22, 0000 × 12 and 1001 × 2.
The sixth 32-bit parameter word is 0, 1 or 2 as raw bits (322, 3 and 41
records). Treating it as a float produces denormals for 44 records.

### Where the current parser loses 35 keys

[materials.py](../tools/conversion/ddm/materials.py) searches for plausible
floats before reading the preceding mode and key. Differences below are
measured relative to the parameter area at record end minus 148.

| Cases | Measurement | Consequence |
| --- | --- | --- |
| 20 | No candidate. Hair names including hear, heir0 and hair1 have mode 1, variant 2, Ks (0.40, 0.38, 0.34), exponent 1000. The search caps it at 512 | 59 imported surfaces use the opaque common shader. Mode 1 normally selects the cutout shader in this exporter |
| 12 | Textureless JRIG_MT records match 13 bytes early. Their aligned first 44 bytes are zero | Apparent Phong values come from the preceding control region. No evidence that rig surfaces should be visible |
| 1 | chr720 tar_met matches 28 bytes early. Word 3 is 6.5, outside the assumed alpha range. Word 10 is 32. Mode 2, key 0x00a47367 | The exporter uses 6.5 as the exponent and loses the key. Its own 0x100 rule requires mat_param1.w = -1. Godot and a fresh export both give +1 |
| 2 | chr921 and chr922 diamond_out have aligned parameters, mode 4 and key 0x00807337 | The mode whitelist discards both keys. The blend operation remains unknown |

Mode counts are 0 × 246, 1 × 90, 2 × 28 and 4 × 2. A structural reader
can preserve unknown modes and raw words without inventing their meaning.
Do not globally relax the float search used by maps. For the tar sign rule,
see [CPU evidence and shader integration](TAR_RENDER_INTEGRATION.md).

The 20 hair atlases were sampled at each decoded triangle's UV centroid
using wrap and a single unfiltered PNG texel. 508 of 32,423 samples had
alpha zero, at least 24 per asset. This shows that transparent texels occur
inside the UV footprint. It does not measure screen coverage or establish
the PS3 threshold, filtering, culling or draw order.

## Coincident surfaces and equipment

The comparison uses identical ordered corners, positions, UVs, normals,
tangents, bitangents, joints and weights after decoding. The following
material pairs differ in color at every corner. The ordinary surface has
RGBA ffffffff. Each corresponding shield independently carries the same
leader color as the armor, consistent with the [existing equipment table](../godot/animation_lab/README.md).

| Armor | Triangles per copy | Shield | Triangles per copy | Leader RGBA |
| --- | ---: | --- | ---: | --- |
| chr301 | 834 | chr920 | 696 | 997f66ff |
| chr302 | 1181 | chr921 | 650 | ffd866ff |
| chr303 | 122 + 1716 | chr922 | 651 | b2b2ffff |

Godot has both copies in all six imported GLBs. The skinned exporter
[includes color in the surface signature](../tools/conversion/glb_export.py).
For chr300 the 719 armor triangles also match in color, so the GLB stores
one primitive with a KHR_materials_variants mapping. The same mechanism
accounts for one repeated triangle in chr136. The chr301–303 duplicates
could compete at identical depth. Selection by enemy rank is a hypothesis.
Do not discard colors, globally merge meshes or infer a PS3 visibility rule
from names. The probe also reports chr510 and repeated same-material parts
on chr921/922, which need separate interpretation.

## Installed assets versus fresh conversions

93 GLBs loaded, zero failed loads, 794 surfaces. The 19 DDMs without a
matching GLB in this directory are chr500, 510, 520, 530, 550, 551, 560,
561, 570, 580, 590, 700, 705, 710, 715, 800, 810, 820 and 830. This is
separate from file discovery inside an exported build.

For a controlled conversion to an empty temporary directory, run the
following for each model of interest. No animations were regenerated.

```sh
out=$(mktemp -d)
for id in chr540 chr370 chr300 chr301 chr100 chr140 chr720 chr746 chr921
do
  python3 tools/conversion/ddm_to_3d.py "game_files/decompressed/KB/chara/$id/$id" \
    "$out/$id" --animations none --material-mode godot
done
```

| Model | DDM triangles | Installed GLB and Godot | Fresh GLB |
| --- | ---: | ---: | ---: |
| chr540 | 36551 | 16475 | 36551 |
| chr370 | 2922 | 2454 | 2922 |
| chr300 | 3416 | 2697 | 2697 |
| chr301 | 3828 | 3828 | 3828 |

chr540 has only material_0 and no texture bindings on all ten imported
surfaces. The fresh output contains body, metal and body_b. chr370 lacks
the 468-triangle metal part in Godot. The GLB counts already differ before
import. For chr300, chr301 and chr370, nine active surfaces with bit
0x00200000 use the common shader. Fresh conversions route those records
to player_darkness. This proves a difference between outputs, without
establishing the history of the installed files or the original PS3 shader
selection. Fresh outputs were inspected on disk, without reimporting them.

### Texture slots and shading

For the 784 surfaces matched by unique material name, compare nonempty
source slots with active base, utility, normal and environment bindings in
that order. This is a role hypothesis. The other ten surfaces are chr540.

- Slots 0 and 2 agree with base and normal names throughout.
- Slot 1 is unbound as utility on 38 surfaces across chr140 (15), chr141
  (20), chr726 (1) and chr746 (2). Names such as chr140_u_02 fail the
  current suffix pattern. The PNG exists. Fresh chr140 still omits it.
- Slot 3 is unbound as environment on chr746 (6), chr970 (1) and chr980
  (1). The latter two names end in _e. Their exact use remains open.
- In the [common shader](../godot/utility/majin_material_common.gdshaderinc),
  227 surfaces enable utility without environment. The sampled scalar only
  contributes inside the environment branch. Changing utility pixels alone
  cannot change the output in this configuration. This does not identify
  the correct replacement formula. See the [RSX evidence](../REVERSE_DDM.md#compiled-shader-verification)
  before changing reflection math.

## Geometry controls

112 files, 602,207 vertices and 781,293 decoded triangles before merging,
77 rigid sections and 585 weighted sections. Every chain leaves 16 bytes.
The fourth word of the 16-byte attribute stream differs from 00003c00
on 305,119 vertices across 55 files. **All 305,119 words match the raw
primary UV bytes exactly.** No independent UV data is demonstrated by
those values. The default word decodes as half floats (0, 1).

Of 774,304 triangles with geometric cross-product magnitude above 1e-7
and absolute UV determinant above 1e-8, positive dot products with the
mean decoded axes occur 773,503 times for the face normal, 772,968 for
dP/du versus tangent and 773,119 for dP/dv versus bitangent. Swapping the
two axes gives 385,615 and 390,215. This argues against a global axis
swap. It cannot validate per-shader sign bits or texture channel conversion.
chr900 declares five transforms, while the motion prefix leaves four in the
decoder. Its palettes reference only IDs 1, 2 and 3. Attachment use is open.

## Next discriminating checks

1. Preserve slot positions, mode, key and raw parameters independently of
   Phong validation. Test the exceptional records before changing rendering.
2. Compare a normal and leader enemy with the same shield design under
   similar lighting. Look for synchronized armor and shield colors, and
   whether both layers appear at once. A draw capture would establish the
   actual pass selection more directly.
3. Film the default player's hair against a bright background during a
   slow camera orbit. Keep the same costume and lighting. This can test
   the silhouette, while a shader or render-state trace is needed for the
   exact alpha threshold.
