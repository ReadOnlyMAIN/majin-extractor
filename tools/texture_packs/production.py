"""Generate and cache Map 513 color and vector textures."""
import hashlib
import json
from pathlib import Path

from concurrent.futures import ProcessPoolExecutor
from PIL import Image

from normal_vectors import reconstruct
from inventory import ROOT, SOURCE, images, read_glb

CORRECTIONS = json.loads(Path(__file__).with_name("bc1_corrections.json").read_text())
NORMAL_MODEL = "4x-Normal-RG0-BC1-corrected"
CACHE = Path("output/texture-packs/cache")
WEIGHTS = {line.split()[1]: line.split()[0] for line in
           Path(__file__).with_name("checkpoints.sha256").read_text().splitlines()}
SWIN = next(k for k in WEIGHTS if k.startswith("003_"))
STONE = {4, 6, 7, 9, 11, 12, 15, 22, 29, 33, 37}
VERSION = "map513-v1"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory():
    rows = json.loads((ROOT / "inventory.json").read_text())["images"]
    for idx, (row, (name, data)) in enumerate(zip(rows, images(*read_glb(SOURCE)), strict=True)):
        if (row["id"] != idx or row["name"] != name or row["sha256"] != hashlib.sha256(data).hexdigest()
                or digest(ROOT / "originals" / name) != row["sha256"]):
            raise ValueError(f"Stale inventory for {name}")
    return rows


def recipe(row, scale, limit):
    actual = min(scale, limit // max(row["size"]))
    if actual not in (2, 4):
        raise ValueError("Unsupported scale or resolution limit")
    if row["uses"] and row["uses"][0]["role"] == "color":
        model = SWIN if row["id"] in STONE else f"RealESRGAN_x{actual}plus.pth"
    else:
        model = "vector"
    signature = WEIGHTS.get(model, model)
    if model == "vector":
        record = CORRECTIONS[str(row["id"])]
        signature = f'{NORMAL_MODEL}:{record["sha256"]}:{record[str(actual)]}'
    key = hashlib.sha256(f'{VERSION}:{row["sha256"]}:{signature}:{actual}'.encode()).hexdigest()
    return actual, model, CACHE / f"{key}.png"


def valid(path):
    stamp = path.with_suffix(".sha256")
    return path.exists() and stamp.exists() and stamp.read_text() == digest(path)


def save(img, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    img.save(tmp, format="PNG", compress_level=2)
    tmp.replace(path)
    path.with_suffix(".sha256").write_text(digest(path))


def colors(rows, scales, limit):
    import torch
    from spandrel import ModelLoader
    from compare import upscale

    jobs = {}
    for row in rows:
        for s in scales:
            scale, model, path = recipe(row, s, limit)
            if model != "vector" and not valid(path):
                jobs.setdefault(model, {}).setdefault(row["id"], {})[scale] = path
    for name, items in jobs.items():
        path = ROOT / "models" / name
        if digest(path) != WEIGHTS[name]:
            raise ValueError(f"Unexpected checkpoint {name}")
        model = ModelLoader().load_from_state_dict(torch.load(path, map_location="cpu", weights_only=True)).eval().cuda()
        for i, targets in items.items():
            print(name, i, list(targets), flush=True)
            src = Image.open(ROOT / "originals" / rows[i]["name"]).convert("RGBA")
            large = upscale(model, src.convert("RGB"))
            for scale, dest in targets.items():
                size = tuple(d * scale for d in src.size)
                out = large.resize(size, Image.Resampling.LANCZOS)
                if rows[i]["alpha"][0] < 255:
                    out.putalpha(src.getchannel("A").resize(size, Image.Resampling.LANCZOS))
                save(out, dest)
        del model


def corrected_normal(src, prediction, gain, scale):
    size = tuple(d * scale for d in src.size)
    if prediction.size != tuple(d * 4 for d in src.size):
        raise ValueError("Unexpected BC1 prediction size")
    result = reconstruct(prediction.resize(size, Image.Resampling.LANCZOS), gain)
    if src.getchannel("A").getextrema()[0] < 255:
        result.putalpha(src.getchannel("A").resize(size, Image.Resampling.BILINEAR))
    return result


def generate_normal(job):
    row, scale, path = job
    record = CORRECTIONS[str(row["id"])]
    prediction = Path("output/normal-models") / f'{row["id"]}-bc.png'
    if digest(prediction) != record["sha256"]:
        raise ValueError(f"Unapproved prediction: {prediction}")
    src = Image.open(ROOT / "originals" / row["name"]).convert("RGBA")
    result = corrected_normal(src, Image.open(prediction), record[str(scale)], scale)
    save(result, path)
    print(row["name"], scale, flush=True)


def normals(rows, scales, limit):
    jobs = {}
    for row in rows:
        for s in scales:
            scale, model, path = recipe(row, s, limit)
            if model == "vector" and not valid(path):
                jobs[path] = (row, scale, path)
    if jobs:
        with ProcessPoolExecutor(4) as pool:
            list(pool.map(generate_normal, jobs.values()))
