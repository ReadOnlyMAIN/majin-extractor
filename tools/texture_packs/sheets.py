"""Build comparison sheets and check dimensions, shared masks and source hashes."""
import hashlib
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path("output/map513-review")
ROWS = json.loads((ROOT / "inventory.json").read_text())["images"]
LABELS = ["Original", "Lanczos", "Real-ESRGAN", "RealESRNet", "SwinIR", "UltraSharp", "Siax"]
SAMPLES = {2: (268, 150), 29: (244, 330), 7: (226, 173), 4: (264, 128),
           21: (106, 210), 31: (371, 355)}
BG = "#11171b"
ACCENT = "#89ddcd"


def title(draw, x, y, text, size=20, color="white"):
    draw.text((x, y), text, font=ImageFont.truetype("DroidSans.ttf", size), fill=color)


def build(scale):
    sheet = Image.new("RGB", (2140, 1740), BG)
    draw = ImageDraw.Draw(sheet)
    title(draw, 22, 16, f"MAP 513    /    {scale}×    •    TEXTURE STUDY", 26, ACCENT)
    title(draw, 22, 56, "Same source area per row    /    Original enlarged with nearest neighbor    /    All masks identical", 18)
    seams = Image.new("RGB", (2140, 880), BG)
    sd = ImageDraw.Draw(seams)
    title(sd, 22, 16, f"MAP 513    /    {scale}×    •    REPEAT TEST    /    Wrap boundary at center", 22, ACCENT)
    for row, (idx, (cx, cy)) in enumerate(SAMPLES.items()):
        src = ROOT / "originals" / ROWS[idx]["name"]
        shutil.copyfile(src, ROOT / "source" / f"{idx}.png")
        original = Image.open(src).convert("RGBA")
        alpha = original.getchannel("A").resize((original.width*scale, original.height*scale), Image.Resampling.LANCZOS)
        y = 134 + row*268
        title(draw, 22, y, ROWS[idx]["name"], 17, ACCENT)
        for col, label in enumerate(LABELS):
            x = 22+col*300
            title(draw, x, 96, label)
            title(sd, x, 65, label)
            img = original if not col else Image.open(ROOT / f"x{scale}/{label}/{idx}.png").convert("RGBA")
            if col:
                assert img.size == alpha.size and img.getchannel("A").tobytes() == alpha.tobytes()
            s = scale if col else 1
            patch = img.crop(((cx-36)*s, (cy-28)*s, (cx+36)*s, (cy+28)*s))
            patch = patch.resize((288, 224), Image.Resampling.NEAREST)
            sheet.paste("#414950", (x, y+28, x+288, y+252))
            sheet.paste(patch, (x, y+28), patch)
            if row < 3:
                wrap = Image.new("RGB", (72*s, 56*s))
                for u in [0, img.width]:
                    for v in [0, img.height]:
                        wrap.paste(img, (36*s-u, 28*s-v))
                seams.paste(wrap.resize((288, 224), Image.Resampling.NEAREST), (x, 110+row*255))
    seams.save(ROOT / f"seams-x{scale}.png")
    sheet.save(ROOT / f"x{scale}.png")


def godot():
    sheet = Image.new("RGB", (1796, 1128), BG)
    draw = ImageDraw.Draw(sheet)
    title(draw, 20, 12, "MAP 513    /    GODOT 4.8    •    FORWARD+    /    Fixed lighting and camera", 23, ACCENT)
    for row, scale in enumerate([2, 4]):
        for col, label in enumerate(LABELS):
            name = f"x{scale}-{label}" if col else "Original"
            img = Image.open(ROOT / "render" / (name+".png"))
            assert img.size == (960, 540)
            x, y = 20+252*col, 62+row*530
            title(draw, x, y, label + (f"  {scale}×" if col else ""), 19)
            sheet.paste(img.crop((456, 30, 696, 510)), (x,y+34))
    sheet.save(ROOT / "godot.png")


def preview():
    sheet = Image.new("RGB", (1100, 644), BG)
    draw = ImageDraw.Draw(sheet)
    title(draw, 16, 10, "MAP 513   /   Carved trim     •     Same area, 2× and 4×", 21, ACCENT)
    for col, label in enumerate(["Lanczos", "Real-ESRGAN", "SwinIR", "UltraSharp", "Siax"]):
        x = 56+col*208
        title(draw, x, 52, label, 18)
        for row, scale in enumerate([2,4]):
            y = 86+row*278
            title(draw, 12, y+116, str(scale)+"×", 20, ACCENT)
            img = Image.open(ROOT / f"x{scale}/{label}/2.png")
            sheet.paste(img.crop(tuple(i*scale for i in [243,117,293,183])).resize((200,264),Image.Resampling.NEAREST),(x,y))
    sheet.save(ROOT/"preview.png")


if __name__ == "__main__":
    for row in ROWS:
        assert hashlib.sha256((ROOT/"originals"/row["name"]).read_bytes()).hexdigest() == row["sha256"]
    (ROOT/"source").mkdir(exist_ok=True)
    shutil.copyfile(Path(__file__).with_name("review.html"), ROOT / "index.html")
    for scale in [2, 4]:
        build(scale)
    godot()
    preview()
