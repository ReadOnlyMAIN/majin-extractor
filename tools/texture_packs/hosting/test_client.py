"""Run the actual downloader in a disposable Godot project with isolated storage."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from prepare import GAME, HOST, ROOT

ENGINE = ROOT / "output/Godot_v4.8-stable_linux.x86_64"


def run(local, voices_only=False):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        textures = folder / "texture_packs"
        textures.mkdir()
        (folder / "language_packs").mkdir()
        shutil.copyfile(GAME.parent / "language_packs/voice_packs.gd", folder / "language_packs/voice_packs.gd")
        (folder / "project.godot").write_text('config_version=5\n[application]\nconfig/name="PackDownloadTest"\n')
        for script in ("pack_catalog.gd", "pack_downloader.gd", "texture_pack_manager.gd"):
            shutil.copyfile(GAME / script, textures / script)
        if local:
            # Only the disposable project accepts the loopback HTTP endpoint.
            endpoint = "http://127.0.0.1:8793"
            catalog = (textures / "pack_catalog.gd")
            source = (HOST / "pack_catalog.gd").read_text().splitlines()
            catalog.write_text("\n".join(f'const ORIGIN := "{endpoint}"' if line.startswith("const ORIGIN :=")
                                         else line for line in source) + "\n")
            client = textures / "pack_downloader.gd"
            client.write_text(client.read_text().replace('begins_with("https://")', f'begins_with("{endpoint}")'))
        shutil.copyfile(Path(__file__).with_name("test_download.gd"), folder / "test.gd")
        env = dict(os.environ, XDG_DATA_HOME=str(folder / "data"), XDG_CACHE_HOME=str(folder / "cache"))
        args = ["--", "--voices-only"] if voices_only else []
        subprocess.run([ENGINE, "--headless", "--path", folder, "--script", "res://test.gd", *args],
                       env=env, timeout=1200, check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--voices-only", action="store_true")
    options = parser.parse_args()
    run(options.local, options.voices_only)
