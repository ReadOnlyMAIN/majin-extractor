"""Locate a PS3 game dump and list what it contains, without extracting it."""

from __future__ import annotations

import re
import struct
from dataclasses import dataclass
from pathlib import Path

CATEGORIES = {
    "characters": "Characters",
    "equipment": "Weapons & items",
    "maps": "Maps",
    "objects": "Interactive objects",
    "props": "Scenery props",
    "textures": "Shared textures",
    "audio": "Music & sounds",
    "interface": "Interface & text",
    "cutscenes": "Cutscene data",
    "data": "Game data",
}
# Categories holding 3D models, which reference the shared textures.
MODEL_CATEGORIES = ("characters", "equipment", "maps", "objects", "props", "cutscenes")
LANGUAGES = {
    "du": "Dutch", "en": "English", "fr": "French", "ge": "German", "it": "Italian",
    "po": "Portuguese", "ru": "Russian", "sp": "Spanish", "us": "English (US)",
}
SHARED_PACKS = ("static", "tex_all", "tex_start", "tex_area1", "tex_area2", "tex_area3",
                "tex_area4", "tex_area5")


@dataclass(frozen=True)
class Resource:
    id: str
    category: str
    title: str
    detail: str
    paks: tuple[Path, ...] = ()
    files: tuple[Path, ...] = ()  # loose files, copied relative to the KB folder

    @property
    def size(self) -> int:
        return sum(path.stat().st_size for path in (*self.paks, *self.files))


def find_kb(selected: Path) -> Path | None:
    """Accept the KB folder itself or any usual parent of a game dump."""
    selected = Path(selected)
    for parent in (selected, *selected.parents):
        if (parent / "package/static.pak").is_file():
            return parent
    tail = "PS3_GAME/USRDIR/finalizedPS3/KB"
    patterns = ["KB", "finalizedPS3/KB", "USRDIR/finalizedPS3/KB", tail, f"*/{tail}", f"*/*/{tail}"]
    for pattern in patterns:
        for candidate in sorted(selected.glob(pattern)):
            if (candidate / "package/static.pak").is_file():
                return candidate
    return None


def pak_index(path: Path) -> list[tuple[str, int, int]]:
    """Return (name, resource type, size) records by reading only the PAK table."""
    with path.open("rb") as stream:
        header = stream.read(0x88)
        if len(header) < 0x88 or header[:4] != b"\0kap":
            raise ValueError(f"{path.name} is not a PAK archive")
        table_size, count = struct.unpack_from(">II", header, 0x80)
        if table_size != count * 0x120 or table_size > path.stat().st_size:
            raise ValueError(f"{path.name} has an unsupported resource table")
        table = stream.read(table_size)
    records = []
    for offset in range(0, len(table), 0x120):
        size, resource_type = struct.unpack_from(">II", table, offset)
        name = table[offset + 16:offset + 272].split(b"\0", 1)[0].decode("ascii", "replace")
        records.append((name, resource_type, size))
    return records


def scan(kb: Path) -> list[Resource]:
    """Group the archives and loose files of a game into user-facing resources."""
    paks = {path.stem: path for path in sorted(kb.rglob("*.pak"))}
    groups: dict[str, list] = {}

    def add(key, category, title, detail, path):
        groups.setdefault(key, [category, title, detail, []])[3].append(path)

    for stem, path in paks.items():
        if match := re.fullmatch(r"chr(\d{3})", stem):
            number = int(match[1])
            if 100 <= number < 200 or 720 <= number < 750:
                add("chr1", "characters", "Tepeu (chr1)", "Player, all costumes and accessories", path)
            elif 200 <= number < 300:
                add("chr2", "characters", "Teotl, the Majin (chr2)", "All armor variants", path)
            elif number >= 900:
                add(stem, "equipment", stem, "Hand-held weapon or item", path)
            else:
                add(stem, "characters", stem, "Character or creature", path)
        elif match := re.fullmatch(r"map(\d+)_\d+", stem):
            add(f"map{match[1]}", "maps", f"Map {match[1]}", "Level geometry and data", path)
        elif re.fullmatch(r"gim\d+", stem):
            add(stem, "objects", stem, "Gimmick: doors, levers, devices", path)
        elif re.fullmatch(r"ins\d+", stem):
            add(stem, "props", stem, "Reusable scenery model placed on maps", path)
        elif re.fullmatch(r"demo\d+", stem):
            add(stem, "cutscenes", stem, "Camera, motion and event data", path)
        elif stem.startswith("tex_"):
            add(stem, "textures", stem, "Textures shared between models", path)
        elif stem in LANGUAGES:
            add(f"text-{stem}", "interface", LANGUAGES[stem], "Text and menu graphics", path)
        else:
            add(stem, "data", stem, "Shared engine data", path)

    resources = [Resource(key, category, title, detail, tuple(found))
                 for key, (category, title, detail, found) in groups.items()]

    def loose(key, category, title, detail, files):
        if files:
            resources.append(Resource(key, category, title, detail, files=tuple(sorted(files))))

    sound = kb / "sound"
    streams = list(sound.glob("ps3/*/*.gtd"))
    banks = list(sound.glob("*.ged"))
    music = [path for path in streams if path.parent.name == "bgm"]
    loose("music", "audio", "Music", "Background music", music)
    voiced: set[Path] = set(music)
    for code, language in LANGUAGES.items():
        voices = [path for path in streams if path.parent.name.endswith(f"_{code}")]
        voices += [path for path in banks if path.stem.endswith(f"_{code}")]
        voiced.update(voices)
        loose(f"voices-{code}", "audio", f"Voices — {language}", "Dialogue lines", voices)
    loose("sound-effects", "audio", "Sound effects", "Effects and resident sound banks",
          [path for path in (*streams, *banks) if path not in voiced])
    loose("vfx-banks", "data", "Visual effect banks", "Particle banks (VPC/VTG)",
          list((kb / "vfx").glob("*.v??")))

    order = list(CATEGORIES)
    return sorted(resources, key=lambda item: (order.index(item.category), item.id))
