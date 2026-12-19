"""Build the CHR1 master-rig physics resource from PS3 SSR, CSR, DDM and ELF."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile

from tools.conversion.cloth_physics import extract
from tools.conversion.softbody_collision import decode_csr
from tools.extraction.pak_extractor import extract_pak
from tools.research.cloth_solver_inspect import EVIDENCE, TOC
from tools.research.tar_cpu_inspect import ElfMemory

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ELF = ROOT / "output/research/motion-names/EBOOT.elf"
DEFAULT_PACKAGES = ROOT / "game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/package"


def solver_parameters(elf):
    raw = elf.read_bytes()
    memory = ElfMemory(raw)
    instructions = {
        **EVIDENCE,
        0xB87514: 0x3BBC0001,  # chain point count = joint count + 1
        0xB83F6C: 0xEDA53024,  # chain mass / point count
        0xB955A0: 0x3B9A0001,  # cloth rows = bones per strand + 1
        0xB9219C: 0x7F3CF1D6,  # columns * rows
        0xB921B4: 0xEDA53024,  # cloth mass / cell count
        0xB9719C: 0x930E0088,  # pin first cell in each column
        0xB9F534: 0x909D00B0, 0xB9F538: 0xD09D00B4,  # initial pass flag and duration
        0xB9F328: 0xC0BF00B4, 0xB9F334: 0xEC853024, 0xB9F344: 0x3B880001,
        0xB9F518: 0x3C604475,  # default gravity
    }
    for pc, expected in instructions.items():
        if memory.word(pc) != expected:
            raise ValueError(f"Unexpected soft-body instruction at {pc:#x}")
    # Three independent column advances for radius, twist and swing.
    strides = {memory.word(pc) & 0xFFFF for pc in (0xB92F24, 0xB930BC, 0xB93254)}
    if strides != {64}:
        raise ValueError("Unexpected SSR cell stride")
    gravity = struct.unpack(">f", memory.read(0xB9F51A, 2) + bytes(2))[0]
    threshold, ratio = struct.unpack(">2f", memory.read(TOC + 0x6D04, 8))
    warmup = memory.toc_float(0xB9F4BC, TOC)
    strength_divisor = memory.toc_float(0xB93844, TOC)
    if strength_divisor != memory.toc_float(0xB85E04, TOC):
        raise ValueError("CHAIN and CLOTH use different movement units")
    return dict(warmup_seconds=warmup, strength_divisor=strength_divisor,
                elf_sha256=hashlib.sha256(raw).hexdigest(), gravity_cm=gravity,
                column_stride=strides.pop() // 4, strain_threshold=threshold,
                correction_ratio=ratio)


def decode_profile(model, ssr, csr, elf, scale=0.01):
    profile = solver_parameters(elf)
    data = extract(model, ssr)
    collision_bytes = csr.read_bytes()
    collisions = decode_csr(collision_bytes)
    profile.update(scale=scale, ddm_sha256=data["model_sha256"], ssr_sha256=data["sha256"],
                   csr_sha256=hashlib.sha256(collision_bytes).hexdigest(),
                   collisions=collisions, groups=[])
    for group in data["chains"] + data["cloths"]:
        cloth = "bone_columns" in group
        columns = group["bone_columns"] if cloth else [group["bones"]]
        tails = group["tail_offsets"] if cloth else [group["tail_offset"]]
        rows = len(columns[0]) + 1
        if rows > profile["column_stride"] or group["mass"] <= 0 or group["update_delta"] <= 0:
            raise ValueError(f"Invalid SSR group {group['group']}")
        indices = [col * profile["column_stride"] + row
                   for col in range(len(columns)) for row in range(rows)]
        params = {k: group[k] for k in ("group", "header_offset", "simulation_enabled",
            "use_motion_gravity", "use_additional_data", "move_strength_raw", "kt", "kb",
            "mass", "air_damping", "update_delta", "check_flag")}
        params["warmup_steps"] = int(struct.unpack(">f", struct.pack(">f",
            profile["warmup_seconds"] / group["update_delta"]))[0]) + 1
        params.update(columns=columns, tails=tails, rows=rows, ks=group.get("ks", 0),
                      cell_mass=group["mass"] / len(indices),
                      collision_ids=[c["index"] for c in collisions if c["check_flag"] & group["check_flag"]])
        for key in ("radius", "angle_limit", "twist_limit"):
            params[key] = [group["additional"][key][i] for i in indices]
        if not cloth:
            params["twist_interpolate_speed"] = group["twist_interpolate_speed"]
            params["normals"] = group["additional"]["normals"][:rows]
        profile["groups"].append(params)
    return profile


def export_profile(packages, elf, destination):
    archives = [packages / "chr100.pak", packages / "static_chara.pak"]
    with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor() as pool:
        for path in archives:
            extract_pak(path, Path(work), pool, quiet=True)
        model = Path(work) / "KB/chara/chr100/chr100"
        profile = decode_profile(model, model.with_suffix(".resource_29509cc1"),
                                 model.with_suffix(".resource_d778dd04"), elf)
    profile["archives"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in archives}
    write_profile(profile, destination)


def write_profile(profile, destination):
    destination.mkdir(parents=True, exist_ok=True)
    # Godot Resource metadata is serialized in exported games as well as in the editor.
    payload = json.dumps(profile, indent=2, allow_nan=False)
    resource = destination / "chr1_softbody.tres"
    resource.write_text('[gd_resource type="Resource" format=3]\n\n[resource]\nmetadata/ps3 = ' + payload + '\n')
    for script in ("player_softbody.gd", "player_armor.gd"):
        shutil.copyfile(ROOT / "godot/utility" / script, destination / script)
    print(f"{resource}: {len(profile['groups'])} groups, {len(profile['collisions'])} colliders")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packages", type=Path, default=DEFAULT_PACKAGES)
    parser.add_argument("--elf", type=Path, default=DEFAULT_ELF)
    parser.add_argument("--project", type=Path, required=True)
    args = parser.parse_args()
    if not (args.project / "project.godot").is_file():
        parser.error(f"No project.godot found in {args.project}")
    export_profile(args.packages, args.elf, args.project / "original_files/decoded/chara")


if __name__ == "__main__":
    main()
