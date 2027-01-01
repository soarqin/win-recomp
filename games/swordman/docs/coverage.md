# Swordman test coverage and save survey

[Port notes](port.md) · [Game README](../README.md) · [Windows Ports](../../../README.md)

## Result and evidence

**Coverage status is Complete on Windows x64.** Both verification runs produced identical comparison reports for every entry. The instrumented and regular builds matched across 106 cases, including every replay input, 186 checkpoint images, game logs, saves and the replay traces after removing counter lines. All 36 stage programs were read. The 106 scripts, outputs and gameplay bitmaps also match the earlier save baseline. Both rebuilt player binaries differ from their respective baseline versions only in PE and debug timestamps and the PDB identifier. Their code sections, game data images and notices match.

| Group | Cases | Entries reached | New entries |
| --- | ---: | ---: | ---: |
| Ordinary gameplay | 32 | 1,157 | 1,157 |
| Menu-loaded prepared saves | 74 | 1,257 | 182 |
| Special entries | 0 | 0 | 0 |
| Compiled entry comparisons | 3,734 | 3,734 | 2,395 |
| Additional randomized comparisons | 4 × 40 samples | 4 | 0 |

Gameplay reached **1,339 / 3,734 (35.86%)**. All tests reached **3,734 / 3,734 (100%)**. The two sets overlap at 1,339 entries. Both the untested and dead-code exclusion lists are empty. See the [survey history](port.md#survey-history) and [entry review](#entry-review).

The earlier save baseline is `.work/swordman/coverage-i2bmyida/`. The current measurement is `.work/swordman/coverage-joebjah9/`. Its `retained/` directory holds both builds, the generator and generated sources, `all-cov.log`, `all-reg.log`, `all-parity.log` and a SHA-256 ledger in `evidence.csv`. The instrumented run writes `probes.tsv` at the measurement root. The second report is preserved as `retained/regular-probes.tsv`. The descending run and negative controls are in `retained/reverse/`, `retained/reverse.log` and `retained/check_audit.log`. The checked `replays.zip` preserves 1,300 files from 212 processes plus the failure controls, logs and reports. The original run directories remain under `.work/swordman/` for the audit. Keep these files off Git and out of releases.

## Scope and inputs

This is a Windows 11 Pro x64 (10.0.26300) save survey of the Taiwanese 1.0.0.1 release on 2026-12-31. The [port notes](port.md#input-and-translation) identify the input. The build uses pcrecomp `c67cc094fe8264dc22783282f63ca9be243ff34b` and FFmpeg `329157f`. The replay clock advances at 25 ticks per second. In-game text comes from the supplied resources. No CD, original runtime DLL or native execution of the original EXE is required.

The survey measures the supported single-player windowed game using the six matching saves and new games. Each run starts at the lifted CRT. The tests navigate the title and confirm a slot, then check the selected file, event program and resulting frames. The batch crosses the campaign by separate saves. It does not simulate one party playing every turn in order. It also does not establish bit-for-bit parity with an unmodified Windows installation, audible device quality or support on other hosts.

[verify.py](../tests/verify.py) identifies the five supplied camp files and one battle save. [survey.py](../tests/survey.py) checks the exact size, SHA-256 and relevant fields of fresh serializer outputs before preparing variants. The game reads those files from another process. No replay changes a running unit or invokes an extra guest function. All descendants of prepared inputs remain in the prepared category, even if a particular process loads an unedited output from that branch.

### Save layout and controls

- A camp record has a 26-byte header and a 3,872-byte state block. The first four bytes in the header and the current camp, story and next-stage fields in the state must describe the chosen transition. The suite keeps the party, carried items, formatting and all unrelated fields from the serialized chapter 29 camp. Thus early scenes can contain a late party. A prepared camp is evidence for the transition, not evidence that the original party had that inventory at that point.
- A battle record starts with two counts, the same state block, then two coordinate pairs and a roster at byte 3,896. The loader at 0x41761A advances by 604 bytes for each roster entry. The rest depends on the map. The suite keeps the original length, slot order, item references, event indices and trailing records. It only changes named fields in matching files. The game applies its own byte mask when serializing. No new file integrity field is synthesized.
- In a unit record, byte 16 starts maximum HP and byte 18 starts current HP. Changing only the maximum to 1 during early format identification produced an inconsistent record and a drawing failure. Those rejected probes are outside the measurement. All low-health cases keep the maximum unchanged. The writer at 0x41827B places the last four bytes of a camp save within the serialized state. The loader at 0x416995 clears the word at offset 0xF1C. Round trips compare the header fields, meaningful state, restored screen and next event program.
- The stage 35 damage control moves one opponent to (20, 77) and leaves its HP intact. Attack and counterattack frames, end-turn input, the exact saved HP and action markers, and an F1 display after a fresh reload all have to agree. The independent `field-loss` run uses the player's unmodified battle input. It ends the turn, moves five steps up, attacks and loses on the enemy response. A 1 HP variant tests an earlier defeat separately.
- Victory in the opening uses the new game's own first battle save. Four enemies remain active at 1 HP around the hero. The observed result includes combat, a change of music, movie 17 and entry into RPG00. The original attack routine and ally decisions run normally.

### Routes and outcomes

| Inputs | Required observation |
| --- | --- |
| Original slots 0–4, saved again and reloaded separately | Identical camp frames and departures into stages 34, 30, 31, 32 and 33 |
| Earlier camps 0–28 | Each loads GD00 at tick 254. Direct departures and keyboard walks through inns and towns reach stages 01–29. The night route includes RPG26 |
| RPG00 shops and RPG07 market | Three different shop assets, item menus and merchant interaction |
| RPG07 first visit | Play the same keys with the visit flag cleared. Expect the music change at tick 1101 and two different story checkpoints |
| Stages 11, 16 and 19 | Wait for the player phase, end the turn and observe the map's non-default enemy tactics at two more checkpoints per stage |
| RPG23 route choice | One branch starts stage 23 and the other starts 24. Both write battle files. The latter reopens the map with F2 |
| Stage 15 | Write and reload during battle. Inspect with F1 and move onto the item tile with Up, Up, Up, Right |
| Stage 23 | Ending turn 33 triggers the scripted defeat at 34. Ending 32 or 34 does not trigger that event on the following turn. This tests an equality event, not a permanent upper limit |
| Stage 31 | Use the second form of the boss. Lower its evasion field from 999 to 300 and current HP to 1. One prepared branch gives the hero weapon 14 already in inventory and reaches CAMP31. In the other, the second party member lands the strike and movies 06, 09, 10 and 13 lead to the title |
| Stage 34 | Move the heart to (16, 46), lower its current HP to 1 and vary only the saved turn across 34, 35 and 36. All three start movies 08, 06, 11, 12, 15, 16 and 14. The first two enter stage 35. The last returns to the title. Earlier story flags are held fixed |
| Stage 35 | Test the first boss, reinforcements and the last split opponent separately. Finishing the latter requires two ordered information dialogs at tick 1075 and a return to the title. No acknowledgment or an early one must fail |

The final dialog check matches the exact caller 0x408E40, information style and the corresponding format prefix from the checked guest image. Only the explicitly scheduled pair can be acknowledged. The regular interactive build shows the real dialogs. No completion message text or user-specific result is needed in a regression log.

### Last six entries and controls

All five original camps had the visit flag set. The `market` and `first-visit` records differ at just byte 378 of GD00.GSF, offset 352 in the decoded state. Changing the 32-bit field from 1 to 0 while keeping the same movement and key sequence reaches 0x43BD30 and 0x43BDA0. The longer stage 11 run adds 0x4433F0, 0x444810 and 0x444AD0. Stage 16 also reaches 0x444AD0. Stage 19 adds 0x4243D0 and shares the first two with stage 11. The inventory stayed fixed and no previous hit was lost.

The initial stage 19 replay failed at tick 654 after adding Esc presses starting at 525. The old checkpoint came from an idle introduction. Repeating the revised inputs reproduced `4274D97A` at 654 and matched the later checkpoints at 3700 and 5900. Keep the failed attempt (`baseline-cov.log`) separate. Two further negative controls, `probe-run-ziruu7yb` without acknowledgment and `probe-run-1blu3v02` with one at 1074, both stopped at the unexpected dialog at 1075. No failed probe contributes to coverage.

## Compiled entry comparisons

Both verification modes build a separate [probe](../../../common/tests/pe_probe.c) with the same generated C chunks, local registers and single-image table used by the game. The player has no probe protocol. The [checker](../tests/paths.py) validates the original executable digest, repeats both local-media changes privately and checks the entire mapped image, including the 136 IAT slots. Unicorn executes the x86 reference only. No original EXE or DLL runs natively.

Every row of [fixtures.tsv](../tests/fixtures.tsv) lists one or more entry VAs, eight general registers and 32-bit memory initializers, all hexadecimal. A dash means no extra words. Each listed address gets its own dispatch. The shared defaults are a scratch stack at 0x280000, a return marker at 0x300000, FS based at 0x10000, EFLAGS 0x202 and an empty x87 stack with control word 0x27F. The float conversion at 0x4512A0 takes one x87 argument. Other inputs include one-row graphics buffers, nonzero map dimensions, short event lists, saved registers, exception frames and synthetic pointer tables. These are synthetic states for individual paths. They carry no player saves or extracted code.

The reference stopped at 2,132 calls, 1,425 returns and 177 jumps outside the owning body. The 17,344,488 reference instruction visits include repeated loop iterations. They are separate from the entry count. Repeating all cases in descending VA order also passed. Negative controls rejected a wrong alias owner, EAX, ESP, carry flag, x87 control word, stack byte and call destination.

Both player builds run the same separate comparison host. The ordinary player itself has no coverage counters. The checker resets pages and registers between entries. The compiled trace must identify both the requested entry and its owner. The reference follows internal branches up to a return, call or transfer outside the owner. The two executions must agree on the destination, all eight registers, defined arithmetic flags, x87 control word, depth and values, and the contents of all pages written by either side. Floating-point values use the pinned checker's relative tolerance of 1e-12 and absolute tolerance of 1e-25. Memory comparisons are exact. For calls, check the x86 continuation and the compiled return marker 0xDEAD0000 in the same stack slot before normalizing that word. The stack probe at 0x457FA0 pushes its return address and transfers indirectly. Check that destination explicitly.

For example, the scanline case at 0x40104C returns after 56 reference instructions. The alias at 0x4016E5 enters 0x4016A0 at its inner label and returns after 11. The drive scanner at 0x4129D0 is also tested independently, up to its call to 0x450F60. Replays still reject any hit on this scanner. The comparison process stops before the callee or import runs. It never needs a CD.

The initial inputs exposed invalid pointers, zero divisors, empty x87 input and unbounded loop counts. The fixed fixtures replace those attempts. Verification aborts on an invalid fixture, reference fault, timeout, unknown target, missing comparison or mismatch. Each successful row of `probes.tsv` retains the module, requested VA, owner, input hash, reference instruction count, last PC, exit kind, destination and result hash. Entry coverage cannot establish every branch, every instruction or every possible caller state.

## Reproduction

Use a clean, unlinked installation with the original six saves. Run from the repository root in PowerShell. Retain each log and its run folders. A missing or changed input triggers a skip, and the audit rejects partial surveys.

```powershell
.\build.cmd swordman --game "D:\Games\Swordman" --verify --coverage *> .work\swordman-cov.log
if ($LASTEXITCODE) { throw "Coverage run failed" }
.\build.cmd swordman --game "D:\Games\Swordman" --verify *> .work\swordman-reg.log
if ($LASTEXITCODE) { throw "Regular run failed" }
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python -m games.swordman.tests.audit .work\swordman-cov.log .work\swordman-reg.log
```

The [audit](../tests/audit.py) pairs cases by stable name, independent of process order. It compares replay scripts, frame files, game logs, saved files, full guest traces after removing hit lines and the per-run bitmap against the hit trace. It requires every stage program, all four 40-case differential checks and identical entry reports from separate processes. It checks the ordered fixture hashes, comparison keys, exact union and empty exclusion and untested lists. Movie checks verify local opening and progression. Esc skips long clips at scripted ticks.

The checked-in files contain only the host, generator, tests and notes. Keep all installations, generated images, binaries, prepared saves, comparison output, bitmaps and checkpoints private.

## Entry review

Every address belongs to Sm_win2.exe. The denominator includes alias entry points. An alias counts only if dispatched by its own VA. Ordinary branches inside the owner can execute the same instructions without going through the alias. None of the 1,926 aliases was dispatched independently during gameplay. The comparison host dispatches each one separately and credits the result only to All tests.

Of the 2,395 entries missed by gameplay, 1,926 are aliases, 393 are compiler runtime bodies and 76 are other bodies. The private `groups.csv` lists the range, type, size and gameplay hit status of each address. The following groups use inclusive start addresses and end just before the next row. The review compared the entry lists, first-hit traces, callers, map scripts and actual data reads. These findings justify ending the save search on this installation. No group was excluded as dead code.

| Start VA | Unhit bodies | Examples | Preconditions, attempts and disposition |
| --- | ---: | --- | --- |
| 00401000 | 14 | 0040104C, 0040143E, 004019D5 | Pixel and text variants. Tried normal DIB, 15 fps movies, item and damage overlays, fading and resizing. The call to 0040143E needs the fullscreen backend. Several other helpers have no direct reference. Changing host size never changes the guest pixel format. |
| 00402B00 | 3 | 004035C0, 00403740, 00403960 | Load failure and dialog handlers plus a short callback. A deliberately missing font reached the error path. This is an unsuccessful startup and stays outside the survey. A save does not repair or select a missing resource. |
| 00404000 | 3 | 00405380, 00408960, 00408C40 | The stage interpreter at 00408F65 reaches these through commands 85, 39 and 82 respectively. None occurs among the 10,298 commands in the 36 matching stage EVENT files. By contrast, command 86 occurs once, in stage 35, and now runs. |
| 00412750 | 7 | 004129D0, 00413180, 00413CD0, 00417B70 | The old drive scanner is bypassed on purpose. The other gaps include secondary refinement states and game-system messages. Inventory preview, forging through the result, fresh reloads and title return exercise the public paths. The same recipe and valid records do not request the alternate empty or error transitions. |
| 00418650 | 7 | 00419080, 0041D540, 0041D620 | Item effects and lists. Tried both inventory columns, different members, equipped and unequipped items, space-held comparison, give and cancel, discard, medicine, three shops and the market. Remaining entries depend on other item flags or list notifications. No specific valid item and menu action selecting them was found in the available records. |
| 00420500 | 8 | 00422460, 004244F0, 0042C180, 0042C400 | Spell and unit helpers. Tested single-target, line and area attacks, summoning, secondary casters, an item movie and both turn owners. Two navigation variants require modes 1 or 2 at 0042CE22. The ordinary navigation path selected mode 0. No supported input choosing the other modes was identified. |
| 0042D000 | 6 | 0042E1E0, 004346D0, 00436450 | Alternate map, text and status rendering. F1, F2, mission descriptions, treasure, party changes, cutscenes and status dialogs were exercised. Remaining calls require a different rendering subtype or conditional status data. The tested maps, ailments and selected units did not supply them. |
| 0043A000 | 7 | 0043A0E0, 0043A2F0, 0043A770, 0043B810 | The town interpreter at 0043AAE4 maps six residual helpers to commands 3, 10, 11, 12, 23 and 25. None occurs in 2,537 commands in 27 matching RPG scripts. The other entry is a callback, with no observed notification during town transitions. RPG07 commands 29 and 30 do exist and required a separate visit-state control. |
| 0043F000 | 10 | 004403B0, 00442360, 00442F70, 00448E00 | Learned-skill state, AI predicates and action selection. The map definitions contain non-default tactics in stages 04, 11, 16, 19 and 29. Extended turns in 11, 16 and 19 tested those modes alongside ordinary and bonus fights. Residual tests depend on more specific combinations of targets, status bits, learned skills and legal movement. Replacing those live fields or calling their internal helpers would leave the scope of a menu-loaded save. |
| 00448F00 | 11 | 0044F3F0, 0044F890, 004506D0, 004506D6 | Fullscreen DirectDraw and DirectSound code. The retail window and sound mode are selected before the first title menu. In-game music and sound toggles change preferences, not the backend. A different backend would require a separate port change. |
| 00450700 | 393 | 00450B38, 00454D32, 00458011 | Statically linked compiler runtime. File and locale operations and four differential samples are separate from the unobserved CRT paths. Rare formatting, allocation failures, dynamic error reporting and exception unwinding cannot be requested through a known valid menu action. Do not count deliberately broken files or direct CRT invocations as play. |

The town and stage command counts use the command offsets in each numbered EVENT file, matching the directory suffix. They exclude additional copies with different names. The survey does not treat arbitrary words in a script or graphic as commands.

## Reopening coverage

Reopen for an executable or map revision, changed code discovery, a different inventory, replay divergence, or a reproducible new input. A useful new report includes the initial save, the selected slot, the key sequence and a visible result or newly reached VA. Preserve the original baseline when comparing. A late save with the same campsite image alone does not establish identical story state.
