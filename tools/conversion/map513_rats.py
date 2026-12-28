"""Decode the motion segments of the talking rat gim650 for bake_map513_rats.gd."""
import json
import sys
from pathlib import Path

from .motion.package import parse_motion_package
from .motion.pose import decode_transform_clip

PACKAGE = Path("game_files/decompressed/KB/motionPackage/gim650/BigEndian/gim650")


def export_clips(package_path, destination):
    package = parse_motion_package(package_path)
    clips = []
    # The package has no motionSequence, so segments keep their physical order.
    for block in package.curve_blocks:
        clip = decode_transform_clip(package, block)
        channels = [[package.skeleton.bone_ids[c["joint"]], c["path"], c["values"]]
                    for c in clip["channels"]]
        clips.append(dict(frames=clip["sample_count"], channels=channels))
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(clips, separators=(",", ":")))


if __name__ == "__main__":
    export_clips(PACKAGE, Path(sys.argv[1]))
