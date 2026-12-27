# Castle particle extraction

Run from the extractor root with the decompressed KB and the resident PS3 banks available.

```sh
.venv/bin/python -m tools.conversion.map513_vfx --project ../../Godot/majin-godot --godot "$PWD/output/Godot_v4.8-stable_linux.x86_64"
.venv/bin/python -m unittest tests.test_map513_vfx
output/Godot_v4.8-stable_linux.x86_64 --headless --path ../../Godot/majin-godot --script "$PWD/tools/validation/map513_vfx.gd"
```

Omit `--project` to stop after extraction. The intermediate directory
`output/map513-vfx` contains the PNGs and `source.json`. The latter retains
the original SQB records, key pools, hierarchy, sparse bindings, decoded
channels, GOB triangles and LPT values. The last step installs the native
resources in `original_files/decoded/map/map513/vfx` and instances
`effects.tscn` under `Map513` in `castle_opening.tscn`. The existing
map transform applies once. Four placeholder flame meshes are removed.

## Evidence

The four LPT groups reference eleven map sequences plus sky sequence 1542.
The common bank supplies shared textures and mesh 113. Texture and model
directories use compact lists. SQB tables at 0x90 and 0x94 preserve empty
slots. For example, 1782 uses slots 1, 3 and 4 for textures 3, 17 and 202.
VTG GOB records use 24-byte vertices and either triangles or strips.
The non-degenerate face count is checked against every model header.

Type 4, 5 and 6 records store two big-endian shorts at 0x58 and 0x5a.
We use them as instance count and duration. Motion and dynamics controllers
are at 0x8c and 0xbc. The appearance controller is at 0x118, 0x138 or
0x15c respectively. The two masks 16 and 12 bytes before each controller
select active and sampled channels. Active unsampled channels have a
float32 base and increment. Sampled channels use half floats and packed
RGBA8, aligned to words. All 522 controllers pass mask and stride checks.

For 1782 node 7 the appearance masks are 0x47 and 0x41. Frame 12 yields
scale (2.6875, 4.25) and rotation 0.351806640625. For 1828 node 3 the
width stays at 0.8 while the height reaches 10 at frame 25.
The Godot conversion stores four RGBAH texels per tick column and layer
group, shared between identical tracks. The spatial shader animates
MultiMesh instances without a per-frame script.

## Interpretation limits

The original runtime has not been reproduced. The conversion assumes the
same 30 ticks/s as the loading effect. It interprets the first dynamics
channel as acceleration and the second as a speed multiplier. Emission
direction, random distribution, start phase, camera-relative sky particles,
mesh UV operations, the fish morph pair and the mesh 113 texture binding
remain approximate. The shader maps blend byte 1 to additive and other
values to alpha blending. It loops over the decoded duration. The original
loop fields, LPT bounds and blend bytes remain available as metadata.
Area activation, type 17 control logic and the original distortion pass
are not simulated. Instance count is a conversion choice, not a measured
simultaneous particle count in the PS3 runtime.

## Shared map pipeline

The shared entry point for the same export is

```sh
.venv/bin/python -m tools.conversion.map_vfx --map 513 --project ../../Godot/majin-godot --godot "$PWD/output/Godot_v4.8-stable_linux.x86_64"
```

Without a project the command extracts only. With a project,
`--resources-only` skips scene integration. A project-relative `--scene`
and a direct child `--parent` select the target explicitly. Only 513 has
a default scene. Other map IDs default to generating resources when a
project is provided. Each map has its own output directory.

`MapProfile` supplies the bank names, mesh and texture slot overrides and
morph pairs. The castle wrapper holds the known exceptions and placeholder
cleanup. The resource baker reads its paths and morph bindings from the job.
The shared converter assumes the two known LPT layouts and the SQB/GOB
formats described above. Repeated placements need an adapter. Additional
controller types and bank layouts need verification before supporting
another map. Only map513 has been tested.

The repeatability test performs two exports into the same temporary
project and checks file contents and instance count. Run it with the local
PS3 files and the Godot binary at the path above.
