"""Rebuild selected ModTentacle characters from their disc archives into Godot."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from tools.conversion.character_vfx import write_character_vfx
from tools.conversion.godot_export import write_godot_utility
from tools.conversion.motion.godot import _write_import_parameters, apply_scene_import_preset
from tools.conversion.tar_assets import write_tar_globals
from tools.extraction.pak_extractor import extract_pak

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_character(name, archive, elf, decoded, project, godot):
    with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor() as pool:
        extract_pak(archive, Path(work), pool, quiet=True)
        kb = Path(work) / "KB"
        source = kb / "chara" / name / name
        if not source.is_file():
            raise FileNotFoundError(source)
        destination = decoded / "chara" / name
        subprocess.run([
            sys.executable, "-m", "tools.conversion.ddm_to_3d", str(source),
            str(destination.parent), "--final", "--material-mode", "godot",
            "--scale", "0.01", "--texture-root", str(kb), "--animations", "all",
            "--ik", "bake", "--ps3-elf", str(elf),
        ], cwd=ROOT, check=True)
        banks = archive.parent.parent / "vfx"
        vfx = write_character_vfx(name, kb, banks, destination, godot)
        if vfx:
            for number, reason in vfx["unsupported"].items():
                print(f"{name}: effect {number} not exported: {reason}")
        report = destination / (name + ".motion.json")
        data = json.loads(report.read_text())
        if not data.get("mod_tentacle") or not data["segments"]:
            raise ValueError(f"No ModTentacle animation data for {name}")
        data["source_archive"] = dict(name=archive.name, sha256=digest(archive))
        for key in ("source_package", "source_sequence"):
            data[key] = Path(data[key]).relative_to(work).as_posix()
        report.write_text(json.dumps(data, indent=2) + "\n")
        glb = destination / (name + ".glb")
        if (project / "project.godot").exists():
            apply_scene_import_preset(glb, project)

        def configure(body):
            lines = [line for line in body.splitlines() if not line.startswith(
                ("import_script/path=", "gltf/embedded_image_handling="))]
            return "\n".join(lines + [
                'import_script/path="res://majin_utility/assign_materials.gd"',
                "gltf/embedded_image_handling=0", ""])
        _write_import_parameters(glb, configure)


def install(source, destination):
    """Preserve existing Godot resource UIDs and import cache references."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix == ".import" and destination.exists():
        original, separator, previous = destination.read_text().partition("[params]")
        params = source.read_text().split("[params]", 1)[1]
        if source.name.endswith(".png.import"):
            from tools.conversion.texture_import import configure_texture_import
            settings = dict(line.split("=", 1) for line in params.splitlines() if "=" in line)
            configure_texture_import(destination.with_suffix(""), settings)
            return
        if separator:
            if previous != params:
                destination.write_text(original + separator + params)
            return
    if not destination.exists() or digest(source) != digest(destination):
        shutil.copyfile(source, destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("characters", type=int, nargs="+")
    parser.add_argument("--packages", type=Path, default=ROOT / "game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB/package")
    parser.add_argument("--elf", type=Path, default=ROOT / "output/research/motion-names/EBOOT.elf")
    parser.add_argument("--project", type=Path, default=ROOT / "output/ps3-characters")
    parser.add_argument("--godot", default="godot", help="Godot 4.8 executable")
    args = parser.parse_args()
    project = args.project.resolve()
    static = args.packages / "static.pak"
    names = [f"chr{number}" for number in dict.fromkeys(args.characters)]
    with tempfile.TemporaryDirectory() as work:
        staging = Path(work)
        decoded = staging / "original_files/decoded"
        bindings = write_tar_globals(staging / "KB", decoded, static)
        bindings["source_archive"] = dict(name=static.name, sha256=digest(static))
        (decoded / "tar_globals/bindings.json").write_text(json.dumps(bindings, indent=2) + "\n")
        for name in names:
            build_character(name, args.packages / (name + ".pak"), args.elf.resolve(), decoded, project, args.godot)
        write_godot_utility(staging / "majin_utility")
        if not (project / "project.godot").exists():
            (staging / "project.godot").write_text(
                'config_version=5\n[application]\nconfig/name="PS3 Characters"\n'
                'run/main_scene="res://animation_lab/animation_lab.tscn"\n')
        if not (project / "animation_lab").exists() or (project / ".ps3-preview").exists():
            (staging / ".ps3-preview").touch()
            shutil.copytree(ROOT / "godot/animation_lab", staging / "animation_lab")
        godot = [args.godot, "--headless", "--path", str(project)]
        # Godot may otherwise import the GLB before its external PNGs.
        for scenes in (False, True):
            for source in sorted(staging.rglob("*")):
                if not source.is_file() or source.name.endswith((".glb", ".glb.import")) != scenes:
                    continue
                install(source, project / source.relative_to(staging))
            subprocess.run([*godot, "--import"], check=True)
    paths = [f"res://original_files/decoded/chara/{name}/{name}.glb" for name in names]
    subprocess.run([*godot, "--fixed-fps", "60", "--script",
                    str(ROOT / "tools/validation/ps3_characters.gd"), "--", *paths], check=True)


if __name__ == "__main__":
    main()
