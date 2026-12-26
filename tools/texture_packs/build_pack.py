"""Build portable, data-only Godot packs for Map 513."""
import argparse
import json
import os
import subprocess
import tempfile
from pathlib import Path

from production import NORMAL_MODEL, SOURCE, colors, digest, inventory, normals, recipe, valid
from webp_assets import QUALITY, encode_jobs

BASE = Path("output/texture-packs").resolve()
SCRIPT = Path(__file__).with_name("pack.gd").resolve()


def assemble(rows, scale, limit, encoded, godot, stage):
    key = f"map513-x{scale}"
    spec = dict(version="1.1.0", map="map513", scale=scale, max_resolution=limit,
                source_sha256=digest(SOURCE), root=f"res://texture_packs/map513/x{scale}/",
                textures=[])
    for row in rows:
        actual, model, path = recipe(row, scale, limit)
        vector = model == "vector"
        asset = encoded[path, vector]
        sha = digest(asset)
        link = stage / f"{sha}.webp"
        if not link.exists():
            link.hardlink_to(asset)
        width, height = row["size"]
        uses = [{k: use[k] for k in ("material", "ddm", "role", "alpha_mode")}
                for use in row["uses"]]
        spec["textures"].append(dict(
            source=row["name"], source_sha256=row["sha256"],
            file="textures/" + Path(row["name"]).with_suffix(".webp").name,
            role="normal" if vector else "color", uses=uses, alpha=row["alpha"][0] < 255,
            width=width*actual, height=height*actual, scale=actual,
            processing=NORMAL_MODEL if vector else model, encoding="lossless" if vector else f"q{QUALITY}",
            sha256=sha, bytes=asset.stat().st_size))
    manifest = stage / f"{key}.json"
    manifest.write_text(json.dumps(spec, indent=2) + "\n")
    output = stage / f"{key}.pck"
    (stage / "project.godot").write_text('config_version=5\n[application]\nconfig/name="TexturePackBuild"\n')
    env = dict(os.environ, XDG_DATA_HOME=str(stage / "data"), XDG_CACHE_HOME=str(stage / "cache"))
    subprocess.run([godot, "--headless", "--path", stage, "--script", SCRIPT, "--",
                    manifest, stage, output], check=True, timeout=240, env=env)
    checksum = digest(output)
    print(key, output.stat().st_size, checksum, flush=True)
    checksum_file = stage / f"{key}.pck.sha256"
    checksum_file.write_text(f"{checksum}  {output.name}\n")
    for item in (output, manifest, checksum_file):
        item.replace(BASE / item.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", type=int, choices=[513], default=513)
    parser.add_argument("--scale", choices=["2", "4", "both"], default="both")
    parser.add_argument("--max-resolution", type=int, choices=[4096, 8192], default=4096)
    parser.add_argument("--godot", type=Path, default=Path("output/Godot_v4.8-stable_linux.x86_64"))
    args = parser.parse_args()
    godot = args.godot.resolve()
    scales = [2, 4] if args.scale == "both" else [int(args.scale)]
    limit = args.max_resolution
    rows = inventory()
    if len(rows) != 39 or sum(bool(row["uses"]) for row in rows) != 37:
        raise ValueError("Map 513 inventory changed, review the material recipes")
    plans = [recipe(row, s, limit) for row in rows for s in scales]
    if any(not valid(path) for _, model, path in plans if model != "vector"):
        colors(rows, scales, limit)
    normals(rows, scales, limit)
    jobs = list(dict.fromkeys((path, model == "vector") for _, model, path in plans))
    encoded = encode_jobs(jobs)
    with tempfile.TemporaryDirectory(dir=BASE) as folder:
        for scale in scales:
            assemble(rows, scale, limit, encoded, godot, Path(folder))


if __name__ == "__main__":
    main()
