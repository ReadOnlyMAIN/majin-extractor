"""Godot texture import settings for exported character resources."""
from pathlib import Path
import re


def configure_texture_import(path: Path, settings: dict[str, str]) -> Path:
    """Merge selected parameters without replacing the resource UID or dependencies."""
    sidecar = Path(str(path) + '.import')
    content = sidecar.read_text() if sidecar.exists() else '[remap]\nimporter="texture"\ntype="CompressedTexture2D"\n\n[params]\n'
    if '[params]' not in content:
        content += '\n[params]\n'
    for key, value in settings.items():
        pattern = r'^' + re.escape(key) + r'=.*$'
        if re.search(pattern, content, re.M):
            content = re.sub(pattern, f"{key}={value}", content, flags=re.M)
        else:
            content = content.replace("[params]", f"[params]\n{key}={value}", 1)
    sidecar.write_text(content)
    return sidecar


def configure_cutout_mipmaps(root: Path, bindings: list[dict]) -> None:
    """Keep cutout coverage stable in Godot 4.8 without rescaling blended alpha."""
    cutouts, protected = set(), set()
    for binding in bindings:
        texture = binding["uniforms"].get("base_texture")
        if not texture:
            continue
        mode = (binding.get("render_state") or {}).get("mode")
        if (binding.get("shader") or "").endswith("/player_darkness.gdshader"):
            protected.add(texture)
        elif mode == "alpha_scissor":
            cutouts.add(texture)
        elif mode != "opaque":
            protected.add(texture)
    for texture in sorted(cutouts - protected):
        configure_texture_import(root / texture, {
            "mipmaps/generate": "true",
            "mipmaps/preserve_alpha_test_coverage": "true",
            "mipmaps/alpha_test_threshold": "0.5",
        })
