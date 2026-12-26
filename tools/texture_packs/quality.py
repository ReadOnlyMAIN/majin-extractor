"""Measure WebP rate versus pixel error on representative approved colors."""
import io
import math
from PIL import Image, ImageChops, ImageStat

from production import ROOT

for quality in [80, 85, 90, 95]:
    sizes = []
    scores = []
    for model, i in [("Real-ESRGAN", 2), ("Real-ESRGAN", 31), ("SwinIR", 29), ("SwinIR", 7)]:
        src = Image.open(ROOT / f"x4/{model}/{i}.png").convert("RGB")
        x, y = src.width//2, src.height//2
        crop = src.crop((x-512, y-512, x+512, y+512))
        stream = io.BytesIO()
        crop.save(stream, format="WEBP", quality=quality, method=6)
        sizes.append(stream.tell())
        diff = ImageChops.difference(crop, Image.open(stream))
        mse = sum(ImageStat.Stat(diff).sum2) / (3*1024**2)
        scores.append(round(10 * math.log10(255**2 / mse), 2))
    print(quality, sum(sizes), scores)
