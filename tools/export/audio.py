"""Decode every MSF stream of the PS3 sound files to Ogg Vorbis with FFmpeg."""

from __future__ import annotations

import re
import struct
import subprocess
from pathlib import Path


def streams(data: bytes):
    """Yield the byte ranges of the MSF streams embedded in a sound file."""
    offset = data.find(b"MSFC")
    while offset >= 0 and offset + 64 <= len(data):
        _, _, channels, size, _ = struct.unpack_from(">4s4I", data, offset)
        end = offset + 64 + size
        if 1 <= channels <= 8 and size and end <= len(data):
            yield offset, end
            offset = data.find(b"MSFC", end)
        else:
            offset = data.find(b"MSFC", offset + 4)


def convert(source: Path, folder: Path) -> tuple[int, int]:
    """Write one .ogg per stream of *source*; return (written, failed)."""
    data = source.read_bytes()
    found = list(streams(data))
    if not found:
        return 0, 0
    # Streamed files carry their authoring name, such as BGM001[L].gtd.
    name = re.search(rb"([A-Za-z0-9_\[\]]{3,})\.gtd\0", data[:found[0][0]])
    stem = f"{name[1].decode()}_{source.stem}" if name else source.stem
    folder.mkdir(parents=True, exist_ok=True)
    written = failed = 0
    for index, (start, end) in enumerate(found):
        target = folder / (f"{stem}.ogg" if len(found) == 1 else f"{stem}_{index:04d}.ogg")
        # Multichannel music is downmixed: Godot plays mono and stereo Vorbis.
        channels = min(2, struct.unpack_from(">I", data, start + 8)[0])
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-y", "-f", "msf", "-i", "-", "-ac", str(channels),
             "-c:a", "libvorbis", "-q:a", "6", str(target)],
            input=data[start:end], capture_output=True,
        )
        if result.returncode:
            failed += 1
            target.unlink(missing_ok=True)
        else:
            written += 1
    return written, failed
