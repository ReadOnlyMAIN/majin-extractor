# Map 513 texture study

Run from the extractor root. The study reads the existing decoded map GLBs and
writes only to `output/map513-review`. It does not build a pack or edit the game.

1. Run `inventory.py` with NumPy and Pillow. Sheets use the system Droid Sans font.
   The registry compares embedded PNG bytes across available map exports.
   UV coordinates outside the unit square indicate wrapping, not necessarily
   a seamless image. Some images are atlases.
2. Place the six checkpoints in `output/map513-review/models` and run
   `compare.py` with PyTorch CUDA and Spandrel. Tested with Python 3.12,
   torch 2.11.0+cu128, torchvision 0.26.0, spandrel 0.4.2, numpy 2.5.5 and Pillow 13.
   Use a fresh output directory when changing weights or inference settings.
3. Create an empty Godot 4.8 Forward+ project at `output/map513-review/lab`
   with a 960 × 540 viewport. Copy `review.gd` into it, create the sibling
   `render` directory and run Godot with `--path output/map513-review/lab
   --resolution 960x540 --script res://review.gd`. The test isolates one wall
   on the actual GLB under dedicated lights. Game scripts are not loaded.
4. Run `sheets.py`, then open `output/map513-review/index.html` locally.
   Keep the adjacent image directories. The two scales use matching fields
   of view, so 2× pixels are doubled in the texture sheets. Render crops are 1:1.

## Checkpoints

- xinntao/Real-ESRGAN releases: RealESRGAN_x2plus.pth (v0.2.1),
  RealESRGAN_x4plus.pth (v0.1.0), RealESRNet_x4plus.pth (v0.1.1).
- JingyunLiang/SwinIR v0.0: 003_realSR_BSRGAN_DFO_s64w8_SwinIR-M_x4_GAN.pth.
- Hugging Face danidarko/upscalers mirror: 4x-UltraSharp.pth and 4x_NMKD-Siax_200k.pth.

## Later integration decisions

Downloads, updates and removal belong on a downloadable content page in Extras.
Graphics settings should offer Original and installed texture packs only.
Use unlisted direct links without a browsable catalog. A shared link does not
provide access control. Validate range requests, redirects and Web CORS before
choosing the host. No upload is part of this study.

## Phase 3 — build both WebP packs

Run from the repository root with the Python environment described above.
Use RealESRGAN_x2plus, RealESRGAN_x4plus and SwinIR for color. Version 1.1.0
requires the approved BC1 outputs under output/normal-models. See the normal
trials below. Run normal_trials.py for inference if needed. The builder checks
the prediction hashes pinned in bc1_corrections.json before applying each
approved scale-specific gain. It keeps alpha separate and reconstructs Z.
A changed prediction needs review before updating those hashes.
The local engine can be overridden with `--godot /path/to/godot`.

```sh
output/upscale-env/bin/python tools/texture_packs/inventory.py
output/upscale-env/bin/python tools/texture_packs/test_pipeline.py
output/upscale-env/bin/python tools/texture_packs/build_pack.py --map 513 --scale both --max-resolution 4096
cd output/texture-packs
sha256sum --check map513-x2.pck.sha256 map513-x4.pck.sha256
```

The two standalone PCKs contain only a manifest and WebP files. Each manifest
lists the source checksum, texture dimensions, actual scale, processing model,
material slots, alpha usage and payload checksums. The 2048 px atlas and its
normal map use 2× in both packs at the 4096 cap. The optional 8192 limit allows
true 4× throughout and requires more memory. Two unbound normals have empty
usage lists. Do not assign them to materials.

Color uses WebP quality 85, method 6. Run `quality.py` to reproduce the crop
comparison. WebP stores renormalized normals losslessly, including alpha.
Use FileAccess and Image.load_webp_from_buffer on the mounted resources.
Generate mipmaps when loading, with renormalization for normals. WebP reduces
download size, but does not compress decoded textures in GPU memory.
Check runtime memory before enabling high resolution packs on Web.

The cache separates inference from WebP encoding. Source hashes, weight hashes
and scale identify inference results. Bump VERSION in production.py after
changing preprocessing or inference. The builder checks cached file hashes,
mounts each temporary PCK with replacement disabled, reads every file back,
checks hashes and dimensions, and generates mipmaps before publishing locally.

## Normal diagnostics and level transition requirements

Use the Godot PC import as the reference for runtime comparisons. From the
extractor root with both packs built and the neighboring game imported, run

```sh
mkdir -p output/normal-review
output/Godot_v4.8-stable_linux.x86_64 --path ../../Godot/majin-godot --script "$PWD/tools/texture_packs/read_normals.gd" -- "$PWD/output/normal-review"
output/upscale-env/bin/python tools/texture_packs/normal_review.py
```

Open `output/normal-review/index.html` with its adjacent data directory and
normals.js. Test RG is a diagnostic control, not a change to the packs.
It retains the red and green components after bilinear resize and reconstructs
blue. Compare elevations near grazing incidence and check angular differences
before choosing a production filter. The preview excludes mip filtering.

For inter-level loading, keep the loading screen visible and gameplay disabled
until the destination scene and its texture overrides are ready. Connect before
adding the scene to the tree or check the manager's loading flag before awaiting
finished. Original quality currently returns immediately without emitting.
Treat skipped, missing and rejected assets as resolved with originals. Report
progress over the active texture entries including skipped items, wait for the
first fully prepared frame, then hand control to the player. Profile decode,
mipmap generation, upload and assignment independently before changing APIs.

### Map 513 AI normal trials

Use the base assets from the normal review command above. Place the two
[RunDevelopment](https://github.com/RunDevelopment/ESRGAN-models/tree/main/normals)
checkpoints and [PBRnxt](https://github.com/aaf6aa/PBRnxt/tree/73ab49a0cc0de5ea70e7aa94fb1a7234dd59ab35)
weights listed in normal_models.sha256 under output/normal-models. Copy
pbrnxt_net.py and its two archs modules there with the same directory layout.
Install timm or replace its DropPath import with DropPath = nn.Identity for
evaluation only. Use a fresh model directory when changing inputs or weights.
The trials reuse the shipped color WebP cache by SHA-256.

```sh
output/upscale-env/bin/python tools/texture_packs/normal_trials.py
output/upscale-env/bin/python tools/texture_packs/pbr_trials.py
output/upscale-env/bin/python tools/texture_packs/normal_study.py
output/upscale-env/bin/python tools/texture_packs/normal_study.py publish
node tools/texture_packs/test_normal_review.cjs
```

The two ESRGAN models use source RG with zero blue. Each predicts native 4×
including the atlas at 8192 px. The installed packs cap that atlas at 4096 px.
PBRnxt is a 4× generator. Its input is the HD albedo reduced to the original
grid. Only the OpenGL normal head is evaluated. Add 35% of the residual above
a 2 px Gaussian blur to corrected BC1 XY and reconstruct Z. Shared normals
have a separate preview for each albedo. Unbound normals have no hybrid.
The offline preview stores opaque RGB PNG data to avoid canvas
premultiplication. No release pack or production alpha is written here.
