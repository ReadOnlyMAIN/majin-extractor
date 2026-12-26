# Player motion selection: numeric evidence, names still unresolved

2026-10-28. No animations are renamed by this investigation.

## User observations used as search anchors

These are observations and expected strings, not names recovered from a file.

| Physical segment | User observation / expected name |
| --- | --- |
| 100, 101 | Crouch; exact names uncertain |
| 175–178, 182–185, 187–188, 227 | Ladder; exact names uncertain |
| 245, 246 | Against a wall (`hari`); exact names uncertain |
| 294, 295, 306–308 | Ordinary idle variants; exact names uncertain |
| 311 | Expected string `c100_0050_cro_turn_90_l_00` |
| 312 | Expected string `c100_0050_cro_turn_90_r_00` |
| 341, 342 | Crouch idle; exact names uncertain |

The user explicitly requested finding the two expected strings through decoding,
not assigning them as manual definitions. They are **search queries only**.

## Selection path found in the executable

The local executable contains a numeric selection path:

1. `0x2c94a0` loads a pair of u16-table pointers and stores them at character
   offsets `+0x199c` and `+0x19a0`. The first pointer pair is at `0xeb1d30`.
2. `0x2d2f50` translates a logical ID: table one uses `2*(id-1)` for IDs
   at most 98; table two uses `2*(id-100)`. Its result is passed through
   `0xbfd770` to `0x71a490`.
3. `0x719950` retains the raw offset-table base. `0x71a490` reads the word
   at `base+4*motion_number`, then adds that offset to the base.
4. Applied to the actual package, word zero is the count, word one the
   skeleton offset. Thus the checked curve entries have engine motion
   number = package slot +1 = physical segment +2.

The probe guards 20 exact instructions and checks that the resulting offsets
address the stated physical blocks. It does not follow equal boundary offsets
to invent name aliases. The active pointer pair/table still depends on runtime
state; no posture names have been assigned to those table modes.

## Measured associations

| Selected table | Logical ID | Engine number | Physical segment |
| --- | --- | --- | --- |
| First, initial pointer | 78 / 82 | 313 | 311 |
| First, initial pointer | 79 / 83 | 314 | 312 |
| First, initial pointer | 58 / 59 | 102 / 103 | 100 / 101 |
| First, pointer shifted by 196 bytes | 58 / 59 | 343 / 344 | 341 / 342 |
| Second, initial pointer | 285 / 286 / 287 / 288 / 289 | 296 / 297 / 308 / 309 / 310 | 294 / 295 / 306 / 307 / 308 |

The pointer shift is explicit at `0x2b6ce4`. It supplies a concrete link between
the two user-observed crouch-idle pairs, without asserting their original names.
The ladder and wall segment selections are also included in the JSON probe output.

For segment 311, the first scalar control changes from 0 to
`+1.5707963705062866`; for 312, from 0 to `-1.5707963705062866`.
Both have 11 frames of duration. Root Euler-Y endpoint differences are also
approximately +pi/2 and -pi/2. These measurements support opposite quarter turns;
they do not recover a text label or fully establish control semantics.

## Searches for the original strings

Neither expected string was found as ASCII, UTF-16LE or UTF-16BE in the examined
executable, chr100 sequence or chr100 curve package. The engine's multiply-then-xor
FNV-1 hash was also tried on short names and full sequence paths, in both byte
orders. The hash implementation is calibrated against `resMotionSequencePackage`
-> `0x108dc1e8`, the actual PAK resource type. No expected-name hash matched.
This negative search does not rule out other encodings or storage elsewhere.

An index scan of **891 local PAKs / 10,645 resource records** finds the chr100
motion sequence and curve package only in `static_chara.pak`. It found no second
version of either resource in those indexes. Archive payloads other than these
resources were not all re-decoded by this scan.

**Result:** numeric selection has been traced for the supplied anchors. The
exact original name strings have not been recovered. Exports retain the
`segment_NNN` names; no manual naming override has been added.

## Reproduce

```bash
python3 -m research.player_motion_selection_probe \
  --elf output/research/motion-names/EBOOT.elf \
  --pak-root game_files/package \
  --json output/research/motion-names/player-selection.json
```

The output records instruction guards, source hashes, table cell addresses,
logical IDs, motion numbers, physical offsets, measured controls and name queries.
It contains no executable or animation payload. Next evidence needed: a further
name-resolution/dictionary path, if one survives in this build, rather than
deriving strings from neighboring names or semantic descriptions.

## Selection coverage and named variants

The two stores at 0x2b6ccc and 0x2b6cec select the first table with or
without a 196-byte shift. Both loads use the same TOC pointer as the first
entry of the player pair. The static scan covers IDs 1–98, shifted IDs 1–96
(stopping at the second pointer), and IDs 100–416 up to the following
array at 0xeab39a. These are storage bounds. The scan does not establish
that every ID is executed. All nonzero selections in these ranges point
directly to an independent curve at the expected package slot.

350 of 367 physical curves occur, including 84 of the 86 anonymous curves.
Slots 401 and 431 have no cell in the scanned ranges. None of the 23
named zero-span slots is selected by those cells. This does not exclude
other call paths. In particular slot 294 is selected through ID 285, which
does not select the zero-span slot 292 named run_wall_01.

Three unnamed slots have a named variant under the same logical ID with
the same duration. The comparison below counts matching animated joint/path
groups, including modes, frame indices, values and tangents. Implicit and
constant-only groups do not count.

| Slot | Logical IDs | Shifted slot | Name on shifted slot only | Matching groups / animated groups on original |
| --- | --- | --- | --- | --- |
| 40 | 14 | 354 | c100_0100_run_03_00 | 32 / 40 |
| 311 | 78, 82 | 350 | c100_0100_cro_turn_90_l_00 | 7 / 20 |
| 312 | 79, 83 | 351 | c100_0100_cro_turn_90_r_00 | 6 / 18 |

These pairs support action descriptions, but copying the alternate name
would collide with a distinct clip. A recursive scan of 1,100 PAK containers
and 13,241 resource entries, including nested archives, recovered 414
ASCII or zero-interleaved ASCII c100 identifiers with a four-digit category,
all in the same chr100 motionSequence in static_chara.pak. Short camera
identifiers like camera0_c100_0 do not follow that naming pattern.

```bash
python3 -m research.player_binding_probe \
  --elf output/research/motion-names/EBOOT.elf --pak-root game_files/package \
  --json output/scalar-fix/player-bindings.json
```

## PPU dispatch and sequence playback

This is static analysis of the executable identified by the SHA-256 in
`player_dispatch_probe.py`. A table hit or branch site is a possible path.
No gameplay trace was captured.

### Action 13 bypasses the logical ID lookup

At 0x2d396c–0x2d3978 the dispatcher sends actions 0–13 to the jump table
at 0x2d3b14. Case 13 leads to 0x2d3ba0. At 0x2d3c10–0x2d3c70 it reads

```
list = *(u32 *)(0xeb1d40 + 4 * (5 * character[6769] + r5 - 1))
motion = list_u16[character_word_at_6752]
```

The next halfword controls the reset. The current nonzero number goes
directly to 0xbfd770 at 0x2d3d08. The code at 0x2b5afc implements the
same list operation. The initializer at 0x2c94d0 stores the pair index
at +6769. For pair zero the five lists are as follows.

| Selector | Address | Physical slots in order | Named controls |
| --- | --- | --- | --- |
| 1 | 0xeab39a | 58, 59, 60 | at_b_01 through 03 |
| 2 | 0xeab3a2 | 53, 54, 55 | at_a_01 through 03 |
| 3 | 0xeab3aa | 300, 301, 302 | at_c_01 through 03 |
| 4 | 0xeab3b2 | 429, 53, 54, 55 | at_e followed by at_a |
| 5 | 0xeab3bc | 433 | at_f |

These add 11 distinct named curves to the previous 350. The six remaining
slots are 379, 387, 388, 401, 431 and 437. Only 401 and 431 are anonymous.
In particular the literal **431** in list 4 is engine number 431 (slot
429). Logical ID 403 in the second table selects slot 428, even though
engine number 403 would select slot 401.

### Empty curve spans and missing sequence names

After setting motion N, both paths call 0x2d25dc then 0x412fd4. The
following three lookups use different bases.

* 0x71a4bc saves N at motion object +68. The curve lookup reads offset
  word N without checking the next boundary.
* 0x2be0d4–0x2be130 initializes +256 from offset word count minus one
  in the package body. This points to the penultimate block. At
  0x2d25f4–0x2d2664 the code reads offset word N−1 there, then the
  first control word. This is group N−2 in the Python curve index.
* 0x413018–0x41302c passes N−1 to 0x4e8dc8. The call at 0x420330
  uses the same convention. The loader at 0x51b730 reads five counts,
  and 0x51bd20 onwards sets the table pointers. The playback routine
  checks four counts at +116 through +128 and reads pointers at +96
  through +108 with the same byte displacement 4×(N−1). The fifth
  count is zero for chr100. The loader's unsigned comparison at
  0x51b98c skips 0xffffffff entries. No name search occurs in this lookup.

All 86 anonymous curves lack records in all four playback tables. All
23 zero-span states have a record at their own index. Their control
groups differ from the groups of the curves at the shared addresses
in 23/23 cases, including 19 first-word differences. Only four shared
addresses lead to anonymous slots (27, 111, 217, 294). For example,
run_wall_01 has N=294, flags 0, and a named sequence at index 293.
The calls at 0x19989c and 0x1998d8 pass logical ID 285, which with pair
zero selects N=296, flags 0x28 and an empty sequence index 295. The
common curve address cannot establish the same state or name.

The report lists immediate arguments to direct branches to 0x2d2f50
for 22 anonymous slots, conditional on table mode. The scan covers ELF
section 2 and accepts a short sequence of instructions preserving r4.
It does not resolve indirect calls, incoming branches or register-derived IDs.

### Crouch turns

The branches at 0x2e4cdc and 0x2e4e74 subtract pi from the angle at
+6572 and compare its absolute difference to 135° and 45°. In the
45° inclusive to 135° exclusive range, negative differences select
78 or 82 and positive differences select 79 or 83. The common writes
at 0x2e4d34 queue action 4 and its ID. The normal case 4 path at
0x2d3d6c can forward r5 through 0x2d39ec to 0x2d2f50.

| IDs | Initial slot | Shifted slot | Measured root turn in both modes |
| --- | --- | --- | --- |
| 78, 82 | 311 | 350 | +90° left |
| 79, 83 | 312 | 351 | −90° right |
| 80, 84 | 309 | 348 | +180° left |
| 81, 85 | 310 | 349 | −180° right |

The probe unwraps the projected heading of joint zero over every frame.
All measurements are within 0.001° of the listed angles. Named 180°
controls and shifted 90° variants establish the direction convention.
The exact original strings for 311 and 312 remain unknown.

```bash
python -m research.player_dispatch_probe \
  --elf output/research/motion-names/EBOOT.elf \
  --json output/scalar-fix/player-dispatch.json
```
