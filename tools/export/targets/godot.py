"""Convert into a Godot 4 project, under original_files/."""

import re
import shutil
import time
from pathlib import Path

from ...conversion.godot_export import write_godot_utility
from ...conversion.motion.godot import _project_scene_preset, _write_import_parameters
from ..job import ROOT
from . import Option, Target

LOCAL_GODOT = sorted(ROOT.glob("output/Godot_v4*_linux.x86_64"))
PROJECT = '''config_version=5

[application]

config/name="Majin assets"
config/features=PackedStringArray("4.8")
'''


def find_godot() -> str:
    found = shutil.which("godot") or shutil.which("godot4")
    return found or (str(LOCAL_GODOT[-1]) if LOCAL_GODOT else "")


def assign_import_script(glb: Path) -> None:
    """Make Godot apply the generated materials when it imports *glb*."""
    def update(body):
        lines = [line for line in body.rstrip().splitlines() if not line.startswith(
            ("import_script/path=", "gltf/embedded_image_handling="))]
        return "\n".join(lines + ['import_script/path="res://majin_utility/assign_materials.gd"',
                                  "gltf/embedded_image_handling=0", ""])
    _write_import_parameters(glb, update)


def drop_imported_scene(project: Path, glb: Path) -> None:
    """Delete the cached import of *glb* so that Godot builds it again."""
    sidecar = Path(str(glb) + ".import")
    if sidecar.is_file():
        for name in re.findall(r'^path="res://(\.godot/imported/[^"/]+)"', sidecar.read_text(), re.MULTILINE):
            (project / name).unlink(missing_ok=True)


class GodotProject(Target):
    id = "godot"
    title = "Godot 4 project"
    summary = "Models with their materials and animations, ready to open in Godot."
    out_label = "Godot project folder"
    default_folder = "output/godot-project"
    order = 30
    options = (
        Option("animations", "Include animations", default="true"),
        Option("import", "Import in Godot when finished", default="true",
               help="Close the project in the Godot editor first."),
        Option("godot", "Godot executable", "program", find_godot()),
    )

    def check(self, out):
        if reason := super().check(out):
            return reason
        if out.is_dir() and any(out.iterdir()) and not (out / "project.godot").is_file():
            return "Choose an existing Godot project or an empty folder."
        return ""

    def notice(self, out):
        if (out / "project.godot").is_file():
            return ("Existing project: assets go to original_files/. Files with the same "
                    "names there are replaced; the rest of the project is left alone.")
        return "A new Godot project will be created in this folder."

    def export(self, job):
        project = job.out
        started = time.time() - 2
        kb = job.prepare()
        project.mkdir(parents=True, exist_ok=True)
        if not (project / "project.godot").exists():
            (project / "project.godot").write_text(PROJECT, encoding="utf-8")
        write_godot_utility(project / "majin_utility", overwrite=False)
        decoded = project / "original_files/decoded"

        folders = job.model_folders()
        # One export of chr100 or chr200 rebuilds the whole costume family.
        chara = kb / "chara"
        for master, pattern in (("chr100", r"chr(1\d\d|7[24]\d)"), ("chr200", r"chr2\d\d")):
            if chara / master in folders:
                folders = [path for path in folders if path == chara / master
                           or path.parent != chara or not re.fullmatch(pattern, path.name)]
        for done, folder in enumerate(folders):
            job.progress(done, len(folders), f"Converting model {folder.name}")
            job.python(
                "tools.conversion.export_folder_to_godot", folder, "--godot-project", project,
                "--animations", "all" if job.flag("animations") else "none",
                "--vfx-banks", job.kb / "vfx",
                *(["--godot", job.options["godot"]] if job.options.get("godot") else []),
                label=folder.name,
            )

        textures = [item for item in job.resources
                    if item.category in ("textures", "interface", "data")]
        if textures:
            selected, job.resources = job.resources, textures
            job.convert_textures(decoded)
            job.resources = selected
        job.convert_audio(project / "original_files/audio")

        glbs = [path for path in decoded.rglob("*.glb") if path.stat().st_mtime >= started]
        # A project with its own scene preset already decides how GLB files import.
        if _project_scene_preset(project / "any.glb", project) is None:
            for glb in glbs:
                assign_import_script(glb)

        if job.flag("import"):
            godot = job.options.get("godot", "")
            if godot and (shutil.which(godot) or Path(godot).is_file()):
                self._import(job, godot, project, glbs)
            else:
                job.fail("Godot was not found: open the project in Godot to import the assets.")

    def _import(self, job, godot, project, glbs):
        """Godot may import a scene before its textures: import the scenes a second time."""
        command = [godot, "--headless", "--path", project, "--import"]
        job.progress(0, 2, "Importing textures in Godot")
        if glbs:
            job.run(command, "Godot import", quiet=True)
            for glb in glbs:
                drop_imported_scene(project, glb)
        job.progress(1, 2, "Importing models in Godot")
        job.run(command, "Godot import")
