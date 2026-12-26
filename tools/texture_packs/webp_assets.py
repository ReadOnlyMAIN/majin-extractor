"""Encode portable WebP payloads and validate alpha and vector data."""
from concurrent.futures import ProcessPoolExecutor
import os

from PIL import Image, ImageChops

from production import CACHE, digest, valid

QUALITY = 85


def encode(job):
    path, vector = job
    label = "lossless" if vector else f"q{QUALITY}"
    target = CACHE / f"{path.stem}-{label}.webp"
    if valid(target):
        return target
    tmp = target.with_suffix(f".{os.getpid()}.tmp")
    with Image.open(path) as src:
        src.save(tmp, format="WEBP", lossless=vector, quality=100 if vector else QUALITY,
                 method=6, alpha_quality=100, exact=True)
        with Image.open(tmp) as result:
            if result.size != src.size or src.mode != result.mode:
                raise ValueError(f"WebP format mismatch for {path}")
            if vector and ImageChops.difference(src, result).getbbox(alpha_only=False):
                raise ValueError(f"Normal data changed in {path}")
            if "A" in src.mode and ImageChops.difference(src.getchannel("A"), result.getchannel("A")).getbbox():
                raise ValueError(f"Alpha changed in {path}")
    tmp.replace(target)
    target.with_suffix(".sha256").write_text(digest(target))
    print(target.name, target.stat().st_size, flush=True)
    return target


def encode_jobs(jobs):
    with ProcessPoolExecutor(max_workers=4) as pool:
        return dict(zip(jobs, pool.map(encode, jobs), strict=True))
