"""Convert to engine-neutral formats: GLB, PNG and Ogg."""

import shutil

from ..job import magic
from . import Option, Target


class OpenFormats(Target):
    id = "open"
    title = "Open formats"
    summary = "GLB models, PNG textures, Ogg sounds. Works with Blender and any engine."
    default_folder = "output/assets"
    order = 20
    options = (Option("animations", "Include animations", default="true"),)

    def export(self, job):
        kb = job.prepare()
        folders = job.model_folders()
        for done, folder in enumerate(folders):
            job.progress(done, len(folders), f"Converting model {folder.name}")
            job.python(
                "tools.conversion.ddm_to_3d", folder, job.out / folder.parent.relative_to(kb),
                "--recursive", "--final", "--material-mode", "pbr", "--scale", "0.01",
                "--texture-root", kb, "--animations", "all" if job.flag("animations") else "none",
                label=folder.name,
            )
        job.convert_textures(job.out)
        job.convert_audio(job.out)
        # Text, data and interface files have no open equivalent: keep them as they are.
        for source in job.selected_files(("interface", "data", "cutscenes")):
            if magic(source) not in (b"\0ddm", b"DDS ", b"\0xet"):
                target = job.out / source.relative_to(kb)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
