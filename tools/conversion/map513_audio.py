"""Extract the castle's localized demo mixes and voice lines, BGM001 and map ambience."""
import re
import struct
import sys
from pathlib import Path

from .title_audio import decode, write_audio

LANGUAGES = {"en": "en", "fr": "fr", "de": "ge", "es": "sp", "it": "it",
             "nl": "du", "pt": "po", "ru": "ru", "ja": "jp"}
DEMOS = {"opening": 529, "hiding": 523, "falling": 520}
# In-game rats: TEXT_animal_612..614 and 624..626 are voiced by these tracks.
# Matched by transcribing the French dialogue streams, not by the scripts.
VOICE_TRACKS = (3012, 3013, 3014, 3024, 3025, 3026)


def extract(root: Path, output: Path, packs: Path | None = None):
    output.mkdir(parents=True, exist_ok=True)
    source = root / "package/PS3_GAME/USRDIR/finalizedPS3/KB/sound/ps3"
    if not (source / "rtd_jp").is_dir() and not (packs and (packs / "ja/source/ps3/rtd_jp").is_dir()):
        raise FileNotFoundError("Japanese voices are required. Supply the language_packs directory.")
    kb = root / "decompressed/KB"
    music = (source / "bgm/eb55bee1.gtd").read_bytes()
    if music[176:182] != b"BGM001":
        raise ValueError("Unexpected castle music")
    pcm, rate = decode(music, 192, 6)
    loop_start, loop_size = struct.unpack_from(">II", music, 216)
    if loop_start + loop_size != len(music) - 256 or loop_start % 96:
        raise ValueError("Unexpected PS3 ADPCM loop")
    (output / "loop.txt").write_text(str(loop_start // 96 * 28 / rate))
    write_audio(output / "music.ogg", pcm, rate, 2)
    bank = (kb / "sound/m0513").read_bytes()
    for i, match in enumerate(re.finditer(b"MSFC", bank)):
        offset = match.start()
        if bank[offset + 20:offset + 24] != b"\0\0\0\x11":
            continue
        pcm, rate = decode(bank, offset, 1)
        write_audio(output / f"ambience_{i}.ogg", pcm, rate, 1)
    for name, number in DEMOS.items():
        demo = f"demo{number}00"
        events = (kb / "demo" / demo / f"{demo}_sound").read_bytes()
        ids = re.findall(rb"\d{10}", events)
        stream = f"{int(ids[-1]):08x}"
        for locale, suffix in LANGUAGES.items():
            relative = Path(f"rtd_{suffix}/{stream}_{suffix}.gtd")
            track = source / relative
            if packs and (packs / locale / "source/ps3").is_dir():
                track = packs / locale / "source/ps3" / relative
            data = track.read_bytes()
            if not data[176:].startswith(f"rtd_{number}[".encode()):
                raise ValueError(f"Unexpected audio for {demo}")
            pcm, rate = decode(data, 192, 6)
            write_audio(output / f"{name}_{locale}.ogg", pcm, rate, 2)
    extract_voices(source, output, packs)


def extract_voices(source: Path, output: Path, packs: Path | None = None):
    """Decode the mono dialogue streams, named after the track stored in their header."""
    for locale, suffix in LANGUAGES.items():
        bank = source
        if packs and (packs / locale / "source/ps3").is_dir():
            bank = packs / locale / "source/ps3"
        tracks = {}
        for track in bank.glob(f"dig*_{suffix}/*.gtd"):
            data = track.read_bytes()
            name = re.search(rb"voice_(\d{4})\.gtd", data[:192])
            if name:
                tracks[int(name.group(1))] = data
        for number in VOICE_TRACKS:
            if number not in tracks:
                raise ValueError(f"Missing voice_{number:04} for {locale}")
            pcm, rate = decode(tracks[number], 192, 1)
            write_audio(output / f"voice{number:04}_{locale}.ogg", pcm, rate, 1)


if __name__ == "__main__":
    extract(Path("game_files"), Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
