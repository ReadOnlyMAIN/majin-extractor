# Contributing

## Setup and tests

```bash
python -m pip install -r requirements-ui.txt
python -m unittest discover -s tests
```

Tests run without game files or a display. Do not commit game files or
extracted assets. Code, comments and commit messages are written in English,
and commits follow [Conventional Commits](https://www.conventionalcommits.org).

## Add an export target (Unreal Engine, Unity, …)

A target is one module in `tools/export/targets/` holding a subclass of
`Target`. It is discovered automatically: the desktop interface shows its card
and options, and `python -m tools.export --target <id>` runs it. No other file
needs to change.

```python
"""Export for MyEngine."""

from . import Option, Target


class MyEngine(Target):
    id = "my-engine"
    title = "My engine"
    summary = "One sentence shown on the format card."
    default_folder = "output/my-engine"
    order = 40  # position among the cards
    options = (Option("animations", "Include animations", default="true"),)

    def export(self, job):
        kb = job.prepare()  # unpack the selection and its dependencies
        folders = job.model_folders()  # folders holding DDM models
        for done, folder in enumerate(folders):
            job.progress(done, len(folders), f"Converting {folder.name}")
            job.python(
                "tools.conversion.ddm_to_3d", folder, job.out / folder.parent.relative_to(kb),
                "--recursive", "--final", "--scale", "0.01", "--texture-root", kb,
                "--animations", "all" if job.flag("animations") else "none",
                label=folder.name,
            )
        job.convert_textures(job.out)  # PNG
        job.convert_audio(job.out)     # Ogg, needs FFmpeg
```

| `Job` member | Use |
| --- | --- |
| `out`, `kb`, `work` | destination, game folder, temporary folder of this export |
| `resources` | what the user ticked; `selected_files(categories)` lists their files |
| `prepare()` | unpack the selection into `work/` and return its `KB` folder |
| `extract(resources, folder)` | unpack without adding dependencies |
| `python()`, `run()` | run a converter and collect its errors |
| `progress()`, `log()`, `fail()` | report to the interface and the command line |

Override `check(out)` to refuse an unsuitable destination and `notice(out)` to
explain what will be written there. `godot.py` is the complete example.

Prefer reading the open formats (GLB, PNG, Ogg) over decoding PS3 formats again.
A decoder improvement belongs in `tools/conversion/`, where every target
benefits from it.

## Name a resource or a category

The catalog comes from the archive names, in `tools/export/game.py`. Give a
resource a name only with evidence from the game (see the research notes).
