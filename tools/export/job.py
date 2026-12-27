"""Shared state and helpers of one export, used by every target."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor, as_completed
from contextlib import redirect_stdout
from dataclasses import dataclass, field
from io import StringIO
from pathlib import Path

from ..extraction.pak_extractor import extract_pak
from . import audio
from .game import MODEL_CATEGORIES, SHARED_PACKS, Resource

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = "@progress"


def magic(path: Path) -> bytes:
    with path.open("rb") as stream:
        return stream.read(4)


def _convert_texture(source: Path, folder: Path) -> str:
    """Convert one texture in a worker process; return an error message or ''."""
    from ..conversion import dds_to_png, xet_to_png
    convert = dds_to_png.convert_dds if magic(source) == b"DDS " else xet_to_png.convert_one
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with redirect_stdout(StringIO()):
            convert(source, folder)
    except Exception as error:
        return f"{source.name}: {error}"
    return ""


@dataclass
class Job:
    kb: Path                      # game KB folder
    out: Path                     # destination chosen by the user
    work: Path                    # temporary folder of this export
    resources: list[Resource]     # what the user selected
    catalog: list[Resource]       # everything the game contains
    options: dict[str, str]
    files: dict[str, set[Path]] = field(default_factory=dict)  # resource id -> extracted files
    problems: list[str] = field(default_factory=list)

    def log(self, message: str) -> None:
        print(message, flush=True)

    def progress(self, done: int, total: int, label: str) -> None:
        print(f"{PROGRESS} {done} {total} {label}", flush=True)

    def fail(self, message: str) -> None:
        self.problems.append(message)
        self.log(f"[ERROR] {message}")

    def flag(self, key: str) -> bool:
        return self.options.get(key, "").lower() in ("1", "true", "yes", "on")

    def extract(self, resources: list[Resource], root: Path) -> None:
        """Unpack archives, including nested ones, into *root* (which receives KB/)."""
        root.mkdir(parents=True, exist_ok=True)
        with ThreadPoolExecutor() as pool:
            for index, resource in enumerate(resources):
                self.progress(index, len(resources), f"Unpacking {resource.title}")
                written = self.files.setdefault(resource.id, set())
                pending = list(resource.paks)
                while pending:
                    archive = pending.pop()
                    found: set[Path] = set()
                    try:
                        with redirect_stdout(StringIO()):
                            extract_pak(archive, root, pool, quiet=True, written=found)
                    except Exception as error:
                        self.fail(f"{archive.name}: {error}")
                    nested = [path for path in found if magic(path) == b"\0kap"]
                    pending += nested
                    written |= found.difference(nested)
                    if archive not in resource.paks:  # a nested archive, now unpacked
                        archive.unlink(missing_ok=True)
                for source in resource.files:
                    target = root / "KB" / source.relative_to(self.kb)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source, target)
                    written.add(target)

    def prepare(self) -> Path:
        """Extract the selection and its dependencies into the work folder."""
        wanted = list(self.resources)
        if any(item.category in MODEL_CATEGORIES for item in wanted):
            chosen = {item.id for item in wanted}
            wanted += [item for item in self.catalog
                       if item.id in SHARED_PACKS and item.id not in chosen]
        self.extract(wanted, self.work)
        self._add_map_props(wanted)
        return self.work / "KB"

    def _add_map_props(self, wanted: list[Resource]) -> None:
        """A map places reusable models listed in its *_ins table: export them too."""
        from ..conversion.hsc_to_foliage import read_hsc_instances
        models: set[str] = set()
        for resource in list(self.resources):
            if resource.category != "maps":
                continue
            for table in self.files.get(resource.id, ()):
                if table.name.endswith("_ins"):
                    try:
                        models.update(item.model_name for item in read_hsc_instances(table))
                    except ValueError as error:
                        self.fail(f"{table.name}: {error}")
        chosen = {item.id for item in wanted}
        extra = [item for item in self.catalog if item.id in models - chosen]
        if extra:
            self.log(f"Adding {len(extra)} scenery models placed on the selected maps.")
            self.extract(extra, self.work)
            self.resources += extra

    def selected_files(self, categories=None) -> list[Path]:
        return sorted({path for item in self.resources
                       if categories is None or item.category in categories
                       for path in self.files.get(item.id, ())})

    def model_folders(self) -> list[Path]:
        return sorted({path.parent for path in self.selected_files() if magic(path) == b"\0ddm"})

    def convert_textures(self, root: Path) -> None:
        """Write the selected XET and DDS textures as PNG, mirroring the KB layout."""
        kb = self.work / "KB"
        sources = [path for path in self.selected_files() if magic(path) in (b"DDS ", b"\0xet")]
        if not sources:
            return
        with ProcessPoolExecutor(max_workers=max(1, (os.cpu_count() or 2) - 1)) as pool:
            tasks = [pool.submit(_convert_texture, path, root / path.parent.relative_to(kb))
                     for path in sources]
            for done, task in enumerate(as_completed(tasks), 1):
                self.progress(done, len(tasks), "Converting textures")
                if task.result():
                    self.fail(task.result())

    def convert_audio(self, root: Path) -> None:
        sources = [(item, path) for item in self.resources if item.category == "audio"
                   for path in sorted(self.files.get(item.id, ()))]
        if not sources:
            return
        if not shutil.which("ffmpeg"):
            self.fail("Sounds were not converted: install FFmpeg and add it to PATH.")
            return
        kb = self.work / "KB"
        failed = 0
        with ThreadPoolExecutor() as pool:
            tasks = [pool.submit(audio.convert, path, root / path.parent.relative_to(kb))
                     for _, path in sources]
            for done, task in enumerate(as_completed(tasks), 1):
                self.progress(done, len(tasks), "Converting sounds")
                failed += task.result()[1]
        if failed:
            self.fail(f"{failed} sound streams could not be decoded by FFmpeg.")

    def run(self, command: list, label: str, quiet: bool = False) -> bool:
        """Run a converter, forwarding its output and counting reported errors."""
        process = subprocess.Popen(
            [str(part) for part in command], cwd=ROOT, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
        )
        for line in process.stdout:
            if quiet:
                continue
            print(line, end="", flush=True)
            if line.startswith(("[ERROR]", "ERROR:")):
                self.problems.append(line.removeprefix("[ERROR]").removeprefix("ERROR:").strip())
        if process.wait():
            self.fail(f"{label} failed (exit code {process.returncode})")
        return not process.returncode

    def python(self, module: str, *args, label: str) -> bool:
        return self.run([sys.executable, "-u", "-m", module, *args], label)
