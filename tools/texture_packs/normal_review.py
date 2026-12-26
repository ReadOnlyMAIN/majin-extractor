"""Generate offline review assets and statistics from the decoded GLB and shipped packs."""
import base64
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

OUT = Path("output/normal-review")
DATA = OUT / "data"
ORIGINALS = Path("output/map513-review/originals")


def measure(image, original_size):
    # Bilinear magnification at matching UVs on a 4x grid, no mipmaps.
    # Split into 32-row chunks with guard rows to bound peak memory.
    w, h = original_size
    scale = image.width // w
    total = 0.
    for y in range(0, h, 32):
        top, bottom = max(0, y-1), min(h, y+33)
        strip = image.crop((0, top*scale, w*scale, bottom*scale))
        for channel in ("R", "G"):
            plane = strip.getchannel(channel).convert("F").resize((w*4, (bottom-top)*4), Image.Resampling.BILINEAR)
            start = (y-top)*4
            a = np.asarray(plane)[start:start+128] / 127.5 - 1
            total += np.sum(a*a, dtype=np.float64)
    return round(float(np.sqrt(total / (w*h*16))), 7)


def asset(src, name, size, imported=False):
    image = src if isinstance(src, Image.Image) else Image.open(io.BytesIO(src)).convert("RGB")
    score = measure(image, size)
    if imported:
        rg = np.array(image, dtype=np.float32)[:, :, :2] / 127.5 - 1
        z = np.sqrt(np.maximum(0, 1 - np.sum(rg*rg, axis=2)))
        image = Image.merge("RGB", (*image.split()[:2], Image.fromarray(np.rint(127.5*(1+z)).astype("uint8"))))
    # Opaque PNG avoids alpha premultiplication and local file canvas restrictions.
    stream = io.BytesIO()
    image.save(stream, format="PNG", compress_level=1)
    data = base64.b64encode(stream.getvalue()).decode()
    (DATA / (name+".js")).write_text('receive("'+name+'","data:image/png;base64,'+data+'")')
    return dict(id=name, width=image.width, height=image.height, rms=score)


def prepare(pair):
    i, row = pair
    name = row["source"]
    source = (ORIGINALS / name).read_bytes()
    assert hashlib.sha256(source).hexdigest() == row["source_sha256"]
    size = Image.open(io.BytesIO(source)).size
    versions = {"source": asset(source, f"{i}-source", size)}
    if row["uses"]:
        versions["godot"] = asset((OUT / ("import-"+name)).read_bytes(), f"{i}-godot", size, True)
    for scale in [2, 4]:
        entry = manifests[scale]["textures"][i]
        assert entry["source"] == name
        raw = (OUT / (f"x{scale}-"+Path(entry["file"]).name)).read_bytes()
        assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
        if scale == 4 and entry["sha256"] == row["sha256"]:
            versions["x4"] = versions["x2"]
        else:
            versions[f"x{scale}"] = asset(raw, f"{i}-x{scale}", size)
        if scale == 4 and entry["sha256"] == row["sha256"]:
            versions["test4"] = versions["test2"]
        else:
            rgb = Image.open(io.BytesIO(source)).convert("RGB")
            test = rgb.resize((entry["width"], entry["height"]), Image.Resampling.BILINEAR)
            versions[f"test{scale}"] = asset(test, f"{i}-test{scale}", size, True)
    print(i, name, [v["rms"] for v in versions.values()], flush=True)
    return dict(index=i, name=name, materials=[u["material"] for u in row["uses"]], versions=versions)


if __name__ == "__main__":
    DATA.mkdir(exist_ok=True)
    manifests = {s: json.loads(Path(f"output/texture-packs/map513-x{s}.json").read_text()) for s in (2,4)}
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(prepare, [(i, r) for i, r in enumerate(manifests[2]["textures"]) if r["role"]=="normal"]))
    base = OUT.parent / "normal-models" / "base.json"
    base.parent.mkdir(exist_ok=True)
    base.write_text(json.dumps(rows, indent=2))
