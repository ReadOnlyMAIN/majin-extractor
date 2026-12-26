"""Generate native-resolution texture trials, with periodic context for tiled maps."""
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from spandrel import ModelLoader

ROOT = Path("output/map513-review")
ROWS = json.loads((ROOT / "inventory.json").read_text())["images"]
MODELS = {"RealESRGAN_x2": "Real-ESRGAN", "RealESRGAN_x4": "Real-ESRGAN",
          "RealESRNet": "RealESRNet", "003_real": "SwinIR",
          "4x-Ultra": "UltraSharp", "4x_NMKD": "Siax"}
SAMPLES = [2, 29, 7, 4, 21, 31]
TILE, PAD = 128, 32


@torch.inference_mode()
def upscale(model, image):
    scale = model.scale
    w, h = image.size
    assert w % TILE == h % TILE == 0
    rgb = np.pad(np.asarray(image), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="wrap")
    result = Image.new("RGB", (w*scale, h*scale))
    for y in range(0, h, TILE):
        for x in range(0, w, TILE):
            tile = rgb[y:y+TILE+2*PAD, x:x+TILE+2*PAD]
            tensor = torch.from_numpy(tile).permute(2, 0, 1)[None].cuda().float()/255
            pred = model(tensor)[0].permute(1, 2, 0)
            p = PAD * scale
            pixels = pred[p:-p, p:-p].mul(255).round().clamp(0, 255).byte().cpu().numpy()
            result.paste(Image.fromarray(pixels), (x*scale, y*scale))
    return result


def run(label, model=None):
    for i in SAMPLES:
        src = Image.open(ROOT / "originals" / ROWS[i]["name"]).convert("RGBA")
        rgb = src.convert("RGB")
        scales = [2, 4] if model is None else ([2] if model.scale == 2 else [4, 2])
        if label == "Real-ESRGAN" and model.scale == 4:
            scales = [4]
        if all((ROOT / f"x{s}/{label}/{i}.png").exists() for s in scales):
            continue
        print(label, i, scales, flush=True)
        large = upscale(model, rgb) if model else rgb
        for s in scales:
            target = ROOT / f"x{s}/{label}/{i}.png"
            target.parent.mkdir(parents=True, exist_ok=True)
            out = large.resize((rgb.width*s, rgb.height*s), Image.Resampling.LANCZOS)
            if ROWS[i]["alpha"][0] < 255:
                out.putalpha(src.getchannel("A").resize(out.size, Image.Resampling.LANCZOS))
            out.save(target, compress_level=2)


if __name__ == "__main__":
    print(torch.cuda.get_device_name(), flush=True)
    run("Lanczos")
    for prefix, label in MODELS.items():
        path = next((ROOT / "models").glob(prefix+"*.pth"))
        print(path.name, hashlib.sha256(path.read_bytes()).hexdigest(), flush=True)
        weights = torch.load(path, map_location="cpu", weights_only=True)
        model = ModelLoader().load_from_state_dict(weights).eval().cuda()
        print(model.architecture.name, model.scale, flush=True)
        run(label, model)
        del model
