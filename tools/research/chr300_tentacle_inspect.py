"""Extract character ModTentacle parameters and cross-check footer dispatch."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

from tools.conversion.motion.package import decode_rig_controls, parse_motion_package
from tools.research.tar_cpu_inspect import ElfMemory, inspect as inspect_tar

TOC = 0xE88F18
BUILD = "4545d083e43159c7d08e83a60e5b342993de79547da5a602aabb18ba809c1f80"


def inspect(elf: Path, motion: Path) -> dict:
    data = elf.read_bytes()
    if hashlib.sha256(data).hexdigest() != BUILD:
        raise ValueError("Unexpected PS3 executable build")
    mem = ElfMemory(data)
    package = parse_motion_package(motion)
    character = int(motion.stem.removeprefix("chr"))
    if package.skeleton is None:
        raise ValueError(f"Missing skeleton for {motion.stem}")
    controls = (decode_rig_controls(package.rig_controls, package.skeleton)
                if package.rig_controls else {"operations": [], "baked": False})
    # PPU 0x2b77d0, 0x2b7884: each entry points to a function descriptor.
    table = mem.word(TOC - 6576)
    gain = mem.toc_float(0x2B77D8, TOC)
    for op in controls["operations"]:
        if not op["handler"]:
            continue
        address = mem.word(mem.word(table + 4 * op["opcode"]))
        if hex(address) != op["handler"] or abs(op["gain_byte"] * gain - op["gain"]) > 1e-6:
            raise ValueError("Unexpected secondary motion dispatch")
    # PPU 0x4cd22c..0x4cd27c: 18 rows, three possible character IDs per row.
    base = mem.word(TOC + 18936)
    rows = (base + 4968 + 52 * i for i in range(18))
    row = next((address for address in rows
                if character in struct.unpack(">3H", mem.read(address, 6))), None)
    if row is None:
        raise ValueError(f"No ModTentacle row for {motion.stem}")
    randomize, count, slow, fast = struct.unpack(">BBff", mem.read(row + 6, 10))
    # Immediate operands of both mulli instructions and the warm-up cmpwi.
    phase_modulus = mem.word(0x48CF90) & 0xFFFF
    if phase_modulus != mem.word(0x48CFD0) & 0xFFFF:
        raise ValueError("Phase initializers disagree")
    refresh_updates = mem.word(0x4F14D4) & 0xFFFF
    pieces = []
    for index in mem.read(row + 16, count):
        address = base + 124 + index * 28
        rate, amplitude, growth, step, twist, flags = struct.unpack(">5fB", mem.read(address, 21))
        if not 2 <= (flags & 127) <= 7:
            raise ValueError(f"Invalid point count at {address:#x}")
        ids = list(mem.read(address + 21, flags & 127))
        virtual = bool(flags & 128)
        bones = ids[:-1] if virtual else ids
        joints = [package.skeleton.bone_ids.index(i) for i in bones]
        parents = [package.skeleton.parent_indices[i] for i in joints]
        if len(bones) < 2 or parents[1:] != joints[:-1]:
            raise ValueError(f"Piece {index} does not match {motion.stem} joint hierarchy")
        pieces.append(dict(index=index, address=hex(address), bone_ids=bones,
                           virtual_tip=virtual, count_flags=flags,
                           phase_rate_deg=rate, amplitude_cm=amplitude,
                           amplitude_step_cm=growth, phase_step_deg=step,
                           twist_rate_deg=twist))
    return dict(elf_sha256=BUILD, character=character, row=hex(row), pieces=pieces,
                randomize_phases=bool(randomize), phase_modulus_deg=phase_modulus,
                length_refresh_updates=refresh_updates, speed_factors=[slow, fast],
                speed_step=mem.toc_float(0x4F14A8, TOC),
                position_weights=struct.unpack(">7f", mem.read(base + 5904, 28)),
                length_squared_slack=mem.toc_float(0x48D038, TOC),
                tar_constants=inspect_tar(data)["constants"],
                secondary_motion=controls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("elf", type=Path)
    parser.add_argument("motion", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.elf, args.motion), indent=2))
