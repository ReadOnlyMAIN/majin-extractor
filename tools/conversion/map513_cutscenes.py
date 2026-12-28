"""Decode the three map 513 demos into per-shot input for bake_cutscenes.gd."""
import json
import re
import struct
import sys
from pathlib import Path

from .motion.package import parse_motion_package
from .motion.pose import decode_transform_clip

DEMOS = {52900: "opening", 52300: "hiding", 52000: "falling"}
# Gimmicks that act in the demos: the breaking floor and the rat.
ACTOR_GIMMICKS = {"gim535", "gim649"}


def camera_shots(data):
    for match in re.finditer(b"\x00tom", data):
        start = match.start()
        duration, = struct.unpack_from(">f", data, start + 136)
        cursor = start + 144
        tracks = []
        for tag, stride, width in [(0x06ff, 20, 4), (1, 20, 4),
                                   (0x05ff, 28, 3), (0x0101, 28, 1)]:
            kind, count, size = struct.unpack_from(">HIB", data, cursor)
            if (kind, count, size) != (tag, duration + 1, stride):
                raise ValueError(f"Unexpected camera track at {cursor}")
            cursor += 8
            values = []
            for frame in range(count):
                time, *value = struct.unpack_from(f">{width+1}f", data, cursor)
                if time != frame:
                    raise ValueError("Non-uniform camera keys")
                values.append(value)
                cursor += stride
            tracks.append(values)
        yield dict(rotation=tracks[0], translation=tracks[2], fov=tracks[3], actors=[])


def export_demo(folder, destination):
    shots = list(camera_shots((folder / "camera0").read_bytes()))
    data = (folder / folder.name).read_bytes()
    # Motion packages are numbered across characters and gimmicks alike.
    records = re.split(rb"KB/(chara|gimmick)/", data)[1:]
    for index, (kind, actor) in enumerate(zip(records[::2], records[1::2])):
        model = actor[:6].decode()
        if kind == b"gimmick" and model not in ACTOR_GIMMICKS:
            continue
        name = f"model{index:03d}"
        package = parse_motion_package(folder / "motionPackage" / name / "BigEndian" / name)
        vectors = [list(map(float, s.split(b","))) for s in re.findall(
            rb"-?\d+\.\d+(?:,-?\d+\.\d+){2,3}", actor)]
        if len(vectors) != 2 * len(shots):
            raise ValueError(f"Unexpected placement count for {name}")
        for i, (shot, block) in enumerate(zip(shots, package.curve_blocks, strict=True)):
            clip = decode_transform_clip(package, block)
            if clip["sample_count"] != len(shot["rotation"]):
                raise ValueError(f"Shot duration mismatch for {name} at {i}")
            channels = [[package.skeleton.bone_ids[c["joint"]], c["path"], c["values"]]
                        for c in clip["channels"]]
            shot["actors"].append(dict(model=model, translation=vectors[i],
                                       rotation=vectors[i + len(shots)], channels=channels))
    destination.mkdir(parents=True, exist_ok=True)
    for i, shot in enumerate(shots):
        (destination / f"{i:03d}.json").write_text(json.dumps(shot, separators=(",", ":")))


if __name__ == "__main__":
    for number, name in DEMOS.items():
        export_demo(Path(f"game_files/decompressed/KB/demo/demo{number}"), Path(sys.argv[1]) / name)
