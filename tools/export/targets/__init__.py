"""Export targets. Every module of this package may add one: see CONTRIBUTING.md."""

from __future__ import annotations

import importlib
import pkgutil
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Option:
    """One setting a target asks for. The interface builds its widgets from these."""
    key: str
    label: str
    kind: str = "flag"  # "flag" or "program" (path to an executable)
    default: str = ""
    help: str = ""


class Target:
    id = ""
    title = ""
    summary = ""          # one short sentence shown on the format card
    out_label = "Destination folder"
    default_folder = "output/export"
    order = 100
    options: tuple[Option, ...] = ()

    def check(self, out: Path) -> str:
        """Return why *out* cannot be used, or an empty string."""
        return "Choose a folder, not a file." if out.exists() and not out.is_dir() else ""

    def notice(self, out: Path) -> str:
        """Tell the user what writing into *out* will do."""
        return "Files with the same names are replaced."

    def export(self, job) -> None:
        raise NotImplementedError


def discover() -> dict[str, Target]:
    for module in pkgutil.iter_modules(__path__):
        importlib.import_module(f"{__name__}.{module.name}")
    targets = sorted((cls() for cls in Target.__subclasses__()), key=lambda item: item.order)
    return {target.id: target for target in targets}
