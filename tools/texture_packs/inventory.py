"""Inspect the embedded PNGs and UV usage of the exported map."""
import hashlib
import io
import json
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path("output/map513-review")
SOURCE = Path("output/decoded/map/map513/map513.glb")


def read_glb(path):
    data = path.read_bytes()
    length, = struct.unpack_from("<I", data, 12)
    return json.loads(data[20:20+length]), memoryview(data)[28+length:]


def images(doc, data):
    for image in doc["images"]:
        view = doc["bufferViews"][image["bufferView"]]
        start = view.get("byteOffset", 0)
        yield Path(image["name"]).name, data[start:start+view["byteLength"]]


def main():
    dest = ROOT / "originals"
    dest.mkdir(exist_ok=True, parents=True)
    doc, data = read_glb(SOURCE)
    rows = []
    hashes = {}
    sheet = Image.new("RGB", (1100, 8*201), "#121920")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("DroidSans.ttf", 13)
    for i, (name, raw) in enumerate(images(doc, data)):
        (dest / name).write_bytes(raw)
        img = Image.open(io.BytesIO(raw))
        digest = hashlib.sha256(raw).hexdigest()
        row = dict(id=i, name=name, size=img.size, sha256=digest, uses=[], shared=[],
                   alpha=img.convert("RGBA").getchannel("A").getextrema())
        rows.append(row)
        hashes[digest] = row
        x, y = i%5*220+6, i//5*201+4
        img.thumbnail((206, 156))
        sheet.paste(img.convert("RGB"), (x+103-img.width//2, y))
        draw.text((x, y+158), f"{i:02}  {name[:-4]}", font=font)
        draw.text((x, y+176), "%d × %d" % row["size"], font=font, fill="#7fd8ca")
    sheet.save(ROOT / "inventory.png")
    for idx, material in enumerate(doc["materials"]):
        coords = []
        for mesh in doc["meshes"]:
            for prim in mesh["primitives"]:
                if prim["material"] != idx:
                    continue
                acc = doc["accessors"][prim["attributes"]["TEXCOORD_0"]]
                view = doc["bufferViews"][acc["bufferView"]]
                assert acc["componentType"] == 5126
                coords.append(np.ndarray((acc["count"], 2), "<f4", data,
                                          view.get("byteOffset", 0)+acc.get("byteOffset", 0),
                                          (view.get("byteStride", 8), 4)))
        uv = np.concatenate(coords)
        for role, slot in [("color", material["pbrMetallicRoughness"]["baseColorTexture"]),
                           ("normal", material.get("normalTexture"))]:
            if slot is None:
                continue
            assert slot.get("texCoord", 0) == 0
            tex = doc["textures"][slot["index"]]
            assert "sampler" not in tex
            rows[tex["source"]]["uses"].append(dict(
                material=material["name"], ddm=material["extras"]["ddm_material_index"],
                role=role, alpha_mode=material.get("alphaMode", "OPAQUE"),
                uv_min=uv.min(0).tolist(), uv_max=uv.max(0).tolist(),
                outside_unit_square=bool(((uv < -0.0001) | (uv > 1.0001)).any())))
    maps = sorted(SOURCE.parents[1].glob("*/*.glb"))
    for path in maps:
        if path != SOURCE:
            for name, raw in images(*read_glb(path)):
                match = hashes.get(hashlib.sha256(raw).hexdigest())
                if match:
                    match["shared"].append([path.stem, name])
    (ROOT / "inventory.json").write_text(json.dumps(dict(
        source=str(SOURCE), scanned=[p.stem for p in maps], images=rows), indent=2))
    for row in rows:
        print(row["id"], row["alpha"], [u["outside_unit_square"] for u in row["uses"]], row["shared"])


if __name__ == "__main__":
    main()
