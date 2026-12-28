"""Extract every VFX sequence of a character, and bake them for Godot.

``KB/effect/<name>`` (an SME table) attaches sequences to the joints of a character.
The sequences come from the resident common bank and from the bank of the character.

    python -m tools.conversion.character_vfx chr300 --out output/chr300-vfx

The command writes the table, the decoded particle parameters and the textures,
without needing Godot.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import shutil
import struct
import tempfile
from pathlib import Path

from ..extraction.pak_extractor import extract_pak
from . import map_vfx
from .chr300_vfx import write_drips, write_eye
from .menu_effects import texture_index

# Field hashes of one attachment record of the SME table.
STATE, ENTRY, EFFECT, JOINT = map(bytes.fromhex, ("a6e758be", "e5ac54e7", "cefdd5b6", "1a1dec49"))
OFFSET = tuple(map(bytes.fromhex, ("c9d7b75f", "cad7b1cc", "cbd7b039")))
# Common sequences leaving tar on the floor, under the joint that carries them.
GROUND_EFFECTS = (900, 901, 902)
DRIP_EFFECT = 139


def attachments(data):
    """Return the effects of a character table: state, effect, joint and offset in cm."""
    if data[:4] != b"\0sme":
        raise ValueError("Expected an SME effect table")

    def value(record, field, fmt):
        return struct.unpack_from(">" + fmt, record, record.index(field) + len(field))[0]

    result = []
    for block in data.split(STATE)[1:]:
        state, = struct.unpack_from(">I", block)
        for record in block.split(ENTRY)[1:]:
            effect = value(record, EFFECT, "H")
            # Effect 0 fills the first state of most tables and names no sequence.
            if effect:
                result.append(dict(state=state, effect=effect, joint=value(record, JOINT, "H"),
                                   offset=[value(record, field, "f") for field in OFFSET]))
    return result


def character_bank(name):
    """Return the name of the bank of a character: chr300 owns kb_enm300."""
    return "enm" + name.removeprefix("chr")


def extract_character_vfx(name, kb, source, out, target=Path("vfx")):
    """Write the decoded parameters and textures of a character into ``out``.

    Return the table records, the extracted effects and the reason of each failure.
    """
    records = attachments((kb / "effect" / name).read_bytes())
    banks = ["common"]
    numbers = {record["effect"] for record in records}
    local = kb / f"vfx/kb_{character_bank(name)}.resource_5e36d32b"
    if local.is_file():
        banks.append(character_bank(name))
        # The bank also holds sequences started by code, without a table entry.
        numbers |= texture_index(local.read_bytes())[1].keys()
    profile = map_vfx.SplashProfile(0, target, tuple(banks))
    supported, missing = [], {}
    with tempfile.TemporaryDirectory() as folder:
        probe = Path(folder)
        for number in sorted(numbers):
            try:
                map_vfx.extract(kb.parents[1], probe, profile, [number], kb, source)
                payload = json.loads((probe / "source.json").read_text())
                if not list(map_vfx.layers(payload)):
                    raise ValueError("No supported particle layer")
                supported.append(number)
            except (ValueError, KeyError, IndexError, struct.error, FileNotFoundError) as error:
                missing[number] = str(error)
    if supported:
        map_vfx.extract(kb.parents[1], out, profile, supported, kb, source)
    return records, supported, missing


def write_character_vfx(name, kb, source, destination, godot):
    """Write ``destination/vfx`` and record it in the material manifest of a character.

    ``source`` holds the resident banks. Return the manifest entry, or ``None``
    when the character has no effect table.
    """
    table = kb / "effect" / name
    local = kb / f"vfx/kb_{character_bank(name)}.resource_5e36d32b"
    if name == "chr300" and local.is_file():
        write_eye(kb, source, destination)
    if not table.is_file():
        return None
    target = Path("original_files/decoded/chara") / name / "vfx"
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        records, supported, missing = extract_character_vfx(name, kb, source, work / "source", target)
        if supported:
            map_vfx.convert(work / "source", work / "stage", godot)
            shutil.copytree(work / "stage" / target, destination / "vfx", dirs_exist_ok=True)
            skipped = json.loads((work / "source/skipped.json").read_text())
        else:
            skipped = []
    drips = list(dict.fromkeys(r["joint"] for r in records if r["effect"] == DRIP_EFFECT))
    if drips:
        write_drips(source, destination)
    report = dict(attachments=records, effects=supported, unsupported=missing,
                  skipped_layers=skipped,
                  ground=[r for r in records if r["effect"] in GROUND_EFFECTS and r["effect"] in supported],
                  drip_bones=drips)
    path = destination / "materials/material_bindings.json"
    if path.is_file():
        manifest = json.loads(path.read_text())
        manifest["vfx"] = {key: report[key] for key in ("effects", "ground")}
        manifest["tar_drip_bones"] = report["drip_bones"]
        path.write_text(json.dumps(manifest, indent=2) + "\n")
    (destination / "vfx").mkdir(parents=True, exist_ok=True)
    (destination / "vfx/effects.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("character", help="resource name, such as chr300")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--root", type=Path, default=Path("game_files"))
    args = parser.parse_args()
    finalized = args.root / "package/PS3_GAME/USRDIR/finalizedPS3/KB"
    archive = finalized / f"package/{args.character}.pak"
    if not archive.is_file():
        parser.error(f"missing {archive}")
    with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor() as pool:
        extract_pak(archive, Path(work), pool, quiet=True)
        kb = Path(work) / "KB"
        if not (kb / "effect" / args.character).is_file():
            parser.error(f"{args.character} has no effect table")
        records, supported, missing = extract_character_vfx(
            args.character, kb, finalized / "vfx", args.out)
    args.out.mkdir(parents=True, exist_ok=True)
    report = dict(attachments=records, effects=supported, unsupported=missing)
    (args.out / "effects.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{args.character}: {len(supported)} effects extracted to {args.out}")
    for number, reason in missing.items():
        print(f"Effect {number} not extracted: {reason}")


if __name__ == "__main__":
    main()
