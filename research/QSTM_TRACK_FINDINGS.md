# qstm blocks: event tracks, no animation reference

2026-12-27. No animation is renamed and no export changes.

## Result

A `qstm` block is the timeline of one named state: its last frame and up to 32
typed event tracks. It does **not** reference another motion or curve segment.
It cannot name the anonymous segments, and it does not describe how composite
states are assembled.

This answers the question left open in `REVERSE_MOTION.md`: there is no
composition bytecode in these blocks.

## Layout

Offsets are relative to the block start. The body follows the common 0x80-byte
resource header.

| Offset | Content |
| --- | --- |
| `+0x80` | u32 last frame |
| `+0x84` | u32 track count `N` |
| `+0x88` | 32 bytes: track index for each type, `0xff` when absent |
| `+0xa8` | u32 offset of the track offset table, from `+0x80` |
| table | `N` u32 track offsets, from `+0x80` |

The type table is read with `type ^ 3` (bytes reversed inside each word).

A track is six u32: type, zero, two flag words, event byte size, zero. Events
follow. A word with the high bit set is one frame; otherwise two words are a
frame range. A size of 4 without data is an empty track.

The loader is at `0x5fe9e0`–`0x5feb78`; `0x4e88dc` walks the tracks and returns
the mask of the types active on the current frame.

## Coverage

Over the 2911 named records of the 33 `chr` sequences:

- every non-zero byte belongs to a field above;
- the 5768 event frame values are all within the state's last frame;
- track types 0–7 and 10–31 occur.

The flag words take 185 distinct values shared across characters. Their meaning
is not decoded, but they are not per-character motion numbers.

## Why anonymous segments have no block

The player and companion of a state are looked up by motion number `N−1` in the
sequence tables (`0x4e8dc8`). An anonymous segment has no record at that index,
hence no `qstm` block.

## Reproduce

```bash
python3 -m research.qstm_track_probe --json output/research/motion-names/qstm-tracks.json
```

Open: the gameplay meaning of each track type and flag word.
