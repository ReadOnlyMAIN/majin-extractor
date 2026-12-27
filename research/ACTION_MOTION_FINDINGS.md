# Which actions play each enemy motion

2026-12-27. No animation is renamed and no export changes.

## Result

`KB/data/action/KBAction` holds 64 action tables. Their command `0x200a` plays a
motion by number. Through these tables, 513 of the 600 anonymous segments of the
linked characters can be tied to an action, next to the named motions that the
same action plays.

This gives the **context** of a segment, not its source name. A sibling name is
not transferred: the earlier shared-offset hypothesis showed how such an
inference can be wrong.

## Evidence

### Proven in the executable

- The action interpreter at `0x20444c` sends command `0x200a` (branch
  `0x2044f8`) to virtual method `+492` of the character object.
- Six virtual tables implement it with `0x1ed760`, which reads the motion number
  at command `+8` and calls `0x2b8468`, then `0xbfd770`. This is the motion
  change already traced for the player.
- Motion number `N` is package slot `N−1`, i.e. exported `segment_(N−2)`.

Command layout observed in the data: `0x200a`, `10`, `N`, two more words
(the fourth is read as the transition length, inferred), then speed `1.0`.

### Inferred from the data

- `KBAction` container: `LNK` entry table, each entry an `ACT` table with a list
  of action records.
- `LinkCharaData`: 17-word records. Words 5, 6 and 8 are action table indices,
  word 10 a record ID and word 12 an index into `PathCharaMotion`. No code path
  was traced for this link.

A (table, character) pair is accepted only when **all** its commands address a
curve or a named record of that character. On the accepted pairs the named
motions group by behaviour: walk and jog cycles together, 90° and 180° turns
together, electric damage variants together.

## Coverage

| Scope | Anonymous segments tied to an action |
| --- | --- |
| chr300–chr380 (19 characters) | 500 / 529 |
| chr500, chr520 | 13 / 32 |
| chr510, chr580, chr590 | 0 / 39 (no accepted pair) |
| chr100, separate player tables | 84 / 86 (see `PLAYER_MOTION_SELECTION_FINDINGS.md`) |

Not covered: chr200, chr530, chr540, chr550, chr560, chr570, chr900 and chr940
(no action table linked). In all, 597 of the 974 anonymous segments have a known
selection path.

## Examples

| Segment | Named motions played by the same action |
| --- | --- |
| chr300 `segment_142` | `0040_scare_01`, `0040_scare_03`, among others |
| chr300 `segment_144` | `0040_dmg_f_03`, `0040_dmg_b_03`, `0040_against_*_03` |

## Reproduce

```bash
python3 -m research.action_motion_probe \
  --elf output/research/motion-names/EBOOT.elf \
  --json output/research/motion-names/action-motions.json
```

The report lists, for each segment, the action tables, action indices and
sibling names.

## Open

- Trace the character-to-table link in code.
- The rejected pairs: variants that reuse another character's table, and
  chr510, chr580, chr590 whose tables do not fit their curves.
- Other commands that change motion (for instance through `0x2b8548`).
- Selection code for the characters without an action table.
- The conditions of each action, to describe when a motion plays.
