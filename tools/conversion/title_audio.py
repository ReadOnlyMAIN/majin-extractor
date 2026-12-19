"""Decode the title music and matched resident cues from the PS3 sound directory."""

import argparse
import struct
import subprocess
from pathlib import Path


def decode(data, offset, channels):
    magic, codec, count, size, rate = struct.unpack_from(">4s4I", data, offset)
    end = offset + 64 + size
    if magic != b"MSFC" or count != channels or end > len(data):
        raise ValueError(f"Unexpected MSF stream at {offset}")
    pcm = subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "msf", "-i", "-", "-ac", str(min(2, channels)),
         "-f", "s16le", "-"], input=data[offset:end], capture_output=True, check=True
    ).stdout
    return pcm, rate


def write_audio(path, pcm, rate, channels):
    options = ["-c:a", "libvorbis", "-q:a", "6"] if path.suffix == ".ogg" else []
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(rate),
         "-ac", str(channels), "-i", "-", *options, str(path)], input=pcm, check=True
    )


def extract(source, output):
    output.mkdir(parents=True, exist_ok=True)
    music = (source / "ps3/bgm/eb55c234.gtd").read_bytes()
    if music[176:182] != b"BGM062":
        raise ValueError("Expected the PS3 BGM062 stream")
    pcm, rate = decode(music, 192, 6)
    write_audio(output / "title.ogg", pcm, rate, 2)
    bank = (source / "resident.ged").read_bytes()
    for name, offsets in {
        "start": (573568, 607360),
        "move": (662656,), "back": (668800,),
    }.items():
        pcm, rate = decode(bank, offsets[0], 1)
        if len(offsets) == 2:
            right, right_rate = decode(bank, offsets[1], 1)
            if len(right) != len(pcm) or right_rate != rate:
                raise ValueError(f"Mismatched channels for {name}")
            stereo = bytearray(len(pcm) * 2)
            for i, channel in enumerate((pcm, right)):
                stereo[2*i::4] = channel[::2]
                stereo[2*i+1::4] = channel[1::2]
            pcm = stereo
        write_audio(output / f"{name}.wav", pcm, rate, len(offsets))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    extract(args.source, args.output)
