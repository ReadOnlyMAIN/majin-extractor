"""Desktop forms and argument lists for the supported Python entry points."""

from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GAME = "game_files/package/PS3_GAME/USRDIR/finalizedPS3/KB"
PACKAGES = f"{GAME}/package" if (ROOT / GAME / "package").is_dir() else "game_files/package"
EXTRACTED = "game_files/decompressed"
KB = f"{EXTRACTED}/KB"
TEXTURES = "output/textures"
PAK = "extraction.pak_extractor"
XET = "conversion.xet_to_png"
DDS = "conversion.dds_to_png"


@dataclass(frozen=True)
class Field:
    label: str
    kind: str = "text"
    default: str | bool = ""
    option: str = ""
    optional: bool = False
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class Tool:
    title: str
    description: str
    module: str
    fields: tuple[Field, ...]

    def commands(self, values, extra=()):
        """Return module and arguments for each step, without invoking a shell."""
        args = []
        for field, value in zip(self.fields, values, strict=True):
            if field.kind == "flag":
                if value:
                    args.append(field.option)
                continue
            value = value.strip()
            if not value:
                if field.optional:
                    continue
                raise ValueError(f"Enter a value for {field.label}.")
            path = ROOT / value
            if field.kind in ("file", "folder", "source"):
                valid = {"file": path.is_file, "folder": path.is_dir, "source": path.exists}
                if not valid[field.kind]():
                    raise ValueError(f"Check {field.label} — {path}")
            if field.kind == "destination" and path.exists() and not path.is_dir():
                raise ValueError(f"Choose a folder for {field.label}.")
            if field.option:
                args.append(field.option)
            args.extend(value.split() if field.kind == "list" else [value])

        if self.module == "pipeline":
            source, extracted, textures = args
            return [
                [PAK, source, "--out", extracted, "--quiet"],
                [XET, extracted, "--out", textures, "--recursive"],
                [DDS, extracted, "--out", textures, "--recursive"],
            ]
        return [[self.module, *args, *extra]]


VFX_MODES = ("Extract only", "Generate Godot resources", "Generate resources and update scene")
LOCAL_GODOT = ROOT / "output/Godot_v4.8-stable_linux.x86_64"
LOCAL_PROJECT = ROOT.parent.parent / "Godot/majin-godot"


class MapVfxTool(Tool):
    def commands(self, values, extra=()):
        mode, number, source, out, project, executable, scene, parent = (v.strip() for v in values)
        if mode not in VFX_MODES or len(number) > 9 or not number.isascii() or not number.isdecimal():
            raise ValueError("Choose a mode and enter a numeric map ID.")
        if not out:
            out = f"output/map{int(number):03d}-vfx"
        if mode == VFX_MODES[0]:
            project = executable = ""
        elif not project or not (ROOT / project / "project.godot").is_file():
            raise ValueError("Choose a Godot project folder containing project.godot.")
        if mode != VFX_MODES[2]:
            scene = parent = ""
        else:
            if int(number) == 513:
                scene = scene or "levels/castle_opening/castle_opening.tscn"
                parent = parent or "Map513"
            if not scene or not parent:
                raise ValueError("Enter both the target scene and its map parent node.")
            base = (ROOT / project).resolve()
            path = (base / scene.removeprefix("res://")).resolve()
            if not path.is_relative_to(base) or path.suffix != ".tscn" or not path.is_file():
                raise ValueError("Choose a .tscn file inside the selected project.")
            scene = path.relative_to(base).as_posix()
        if mode == VFX_MODES[1]:
            extra = ["--resources-only", *extra]
        return super().commands(["", number, source, out, project, executable, scene, parent], extra)


archives = Field("PAK file or folder", "source", PACKAGES)
extracted = Field("Extracted files", "destination", EXTRACTED)
textures = Field("PNG folder", "destination", TEXTURES)
recursive = Field("Include subfolders", "flag", True, "--recursive")
texture_fields = (
    Field("File or folder", "source", EXTRACTED),
    Field("PNG folder", "destination", TEXTURES, "--out"), recursive,
)
animations = Field("Animations", "text", "all", "--animations")
ik = Field("Inverse kinematics", "choice", "bake", "--ik", choices=("bake", "off"))
elf = Field("PS3 executable", "file", "output/research/motion-names/EBOOT.elf", "--elf")
packages = Field("Package folder", "folder", PACKAGES, "--packages")
kb = Field("KB folder", "folder", KB, "--kb-root")
godot = Field("Godot executable", "program", "", "--godot", optional=True)
flash = Field("Flash folder", "folder", f"{KB}/flash")
report = Field("JSON report", "save", "", "--output", optional=True)
json_flag = Field("Print JSON", "flag", False, "--json")

GROUPS = {
    "Extraction & conversion": [
        Tool("Extract & convert textures", "Extract PAK archives, then convert XET and DDS textures to PNG in all subfolders.",
             "pipeline", (archives, extracted, textures)),
        Tool("Extract archives", "Unpack one PAK file or scan a folder for archives.",
             PAK, (archives, Field("Extracted files", "destination", EXTRACTED, "--out"),
                   Field("Worker threads", "text", "", "--workers", optional=True),
                   Field("Only show summaries", "flag", True, "--quiet"))),
        Tool("XET to PNG", "Convert PS3 XET textures to PNG.", XET, texture_fields),
        Tool("DDS to PNG", "Convert compressed DDS textures to PNG.", DDS, texture_fields),
        Tool("DDM to GLB", "Choose a model or folder. For animations, enter all, none or comma-separated names.",
             "conversion.ddm_to_3d", (
                 Field("DDM file or folder", "source"), Field("GLB folder", "destination", "output/models"),
                 Field("Materials", "choice", "pbr", "--material-mode", choices=("pbr", "godot", "original-godot")),
                 Field("Animations", "text", "none", "--animations"), ik,
                 Field("Scale", "text", "0.01", "--scale"), recursive,
                 Field("Only export GLB", "flag", True, "--final"))),
        Tool("Inspect motion", "List motion data for one or more asset names separated by spaces.",
             "conversion.motion", (Field("Asset names", "list", "chr100"), kb,
                                   Field("Show curve statistics", "flag", False, "--curve-stats"))),
    ],
    "Godot": [
        MapVfxTool("Map VFX", "Extract particles from the original game files. Only map513 has been verified. "
                   "Scene integration updates the selected scene on disk.", "conversion.map_vfx", (
                       Field("Mode", "choice", VFX_MODES[0], optional=True, choices=VFX_MODES),
                       Field("Map ID", "text", "513", "--map"),
                       Field("Game files", "folder", "game_files", "--root"),
                       Field("Extraction folder", "destination", "", "--out", True),
                       Field("Godot project", "folder", str(LOCAL_PROJECT) if (LOCAL_PROJECT / "project.godot").is_file() else "", "--project", True),
                       Field("Godot executable", "program", str(LOCAL_GODOT) if LOCAL_GODOT.is_file() else "", "--godot", True),
                       Field("Target scene", "scene", "", "--scene", True),
                       Field("Parent node", "text", "", "--parent", True))),
        Tool("Export a folder", "Choose a folder under KB. Leave the project blank to export into output/decoded.",
             "conversion.export_folder_to_godot", (
                 Field("Source folder", "folder"), Field("Godot project", "folder", "", "--godot-project", True),
                 Field("Output override", "destination", "", "--output-root", True), animations, ik,
                 Field("Preview without writing", "flag", False, "--dry-run"))),
        Tool("Import characters", "Enter numeric IDs separated by spaces. Creates or updates a Godot project and runs Godot.",
             "conversion.import_ps3_characters", (Field("Character IDs", "list", "100"), packages, elf,
                 Field("Project folder", "destination", "output/ps3-characters", "--project"), godot)),
        Tool("HSC to foliage", "Convert a map instance table such as map101_ins to a Godot resource.",
             "conversion.hsc_to_foliage", (Field("HSC file", "file"), Field("Foliage resource", "save", "output/foliage/foliage.tres"),
                 Field("Position scale", "text", "0.01", "--position-scale"), Field("Mirror Z", "flag", False, "--reflect-z"))),
        Tool("Player soft body", "Install player physics profiles in an existing project.",
             "conversion.player_softbody", (packages, elf, Field("Godot project", "folder", "", "--project"))),
        Tool("Tar textures", "Install the original global textures for tar materials.",
             "conversion.tar_assets", (kb, Field("Output folder", "destination", "output/decoded", "--output-root"),
                                       Field("Static archive", "file", "", "--static-pak", True))),
    ],
    "Title & menus": [
        Tool("Title images", "Render the forest, logo and copyright images.", "conversion.title_menu",
             (flash, Field("Image folder", "destination", "output/title/images"))),
        Tool("Title animation", "Export the title movie as a Godot scene.", "conversion.title_motion",
             (flash, Field("Scene folder", "destination", "output/title/motion"))),
        Tool("Title audio", "Decode music and sound cues. Requires ffmpeg on PATH.", "conversion.title_audio",
             (Field("Sound folder", "folder", f"{GAME}/sound"), Field("Audio folder", "destination", "output/title/audio"))),
        Tool("Menu interface", f"Reassemble split textures from {KB}/flash.", "conversion.menu_interface",
             (Field("Image folder", "destination", "output/menu_research/interface", "--out"),)),
        Tool("Menu effects", "Decode effects from the VPC and VTG banks.", "conversion.menu_effects",
             (Field("VFX folder", "folder", f"{GAME}/vfx", "--source"),
              Field("Image folder", "destination", "output/menu_research/effects", "--out"))),
    ],
    "Validation": [
        Tool("Check animation", "Validate a GLB with its adjacent .motion.json report in Godot.", "validation.check_godot_animation",
             (Field("GLB file", "file"), godot, report, Field("Direct import", "flag", False, "--direct"))),
        Tool("Check tar rendering", "Compare a GPU capture with the reference calculation.", "validation.check_tar_gpu",
             (Field("Capture", "file"), report)),
    ],
    "Research": [
        Tool("Inspect shaders", "Read sampler bindings from a shader or folder.", "research.shader_inspect",
             (Field("Shader or folder", "source"), Field("Program dump", "destination", "", "--dump-programs", True), json_flag)),
        Tool("Disassemble fragment", "Read a shader resource or raw .fp file.", "research.rsx_fp_disasm",
             (Field("Fragment program", "file"), json_flag)),
        Tool("Decode tar shaders", "Decode shader programs and write a JSON report.", "research.tar_shader_decode",
             (Field("Shader folder", "folder", f"{KB}/shader"), Field("Output folder", "destination", "output/shaders/tar"))),
        Tool("Inspect tar CPU", "Inspect tar parameters in a local PS3 ELF.", "research.tar_cpu_inspect",
             (Field("PS3 executable", "file"), report)),
        Tool("Player model usage", "Inspect player model references.", "research.player_model_usage", (kb, elf, report)),
        Tool("Inspect tentacles", "Inspect CHR300 motion controls.", "research.chr300_tentacle_inspect",
             (Field("PS3 executable", "file"), Field("Motion file", "file"))),
        Tool("Inspect cloth", "Inspect solver data and write a JSON report.", "research.cloth_solver_inspect",
             (elf, Field("Model", "file", f"{KB}/chara/chr100/chr100", "--model"),
              Field("SSR file", "file", f"{KB}/chara/chr100/chr100.resource_29509cc1", "--ssr"),
              Field("JSON report", "save", "output/cloth.json", "--output"))),
    ],
}
