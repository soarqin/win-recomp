# EKD2 coverage and save survey

[Port notes](port.md#coverage) · [Build](../README.md) · [Windows Ports](../../../README.md)

## Result

**Complete on Windows x64.** Gameplay reached **4,259 / 7,001 (60.83%)**. All tests reached **7,001 / 7,001 (100%)**. No entry was excluded. The eligible keys equal the comparison keys and the union exactly. Both `untested.txt` and `excluded.txt` are empty.

| Group | Replays | Entries reached | Additional entries |
| --- | ---: | ---: | ---: |
| Ordinary | 33 | 4,035 | 4,035 |
| Menu-loaded prepared saves | 127 | 3,810 | 224 |
| Special entries | 0 | 0 | 0 |
| Independent compiled comparisons | Separate probe | 7,001 | 2,742 |

The final instrumented and plain builds matched all 160 input scripts, 578 stills, 155 E2S snapshots, settings files and 7,001 probe rows. File accesses, dialog responses, wave requests, input events and video logs also agreed. The 155 snapshots include loaded files. The guest wrote new save files in 67 processes per build. Two additional shutdown processes ran outside the gameplay totals. The [reuse review](port.md#toolchain-review) retained the current pcrecomp revision.

### Private evidence

The baseline is `.work/ekd2/coverage-1mnuh0oh`. The 158-replay survey is `coverage-qjoo4yej`. The final 160-replay pair uses `coverage-lv4tqhd6` and `comparisons-jdh03tiv` under `.work/ekd2/`. The inventory gained 488 gameplay hits and lost none, with no change of keys. The [parity checker](../tests/parity.py) rejected pairing the earlier 158 scripts with the 160-script regular build. Use `complete/capacity.log` and `complete/plain.log` for the matching run. Its comparison is in `complete/final-parity.log`.

`complete/retained.zip` preserves both player builds, generated sources, test inputs and outputs, entry reports, bitmaps, logs, saves and failure controls. All 3,577 files were read back and checked against SHA-256 digests in `complete/evidence.csv`. The ordered inventory digest is `8aafcb2bd55ca9bc7bd7cac05274282d3c512927ca73e5d29cea5c147e6ae008`. The probe report digest is `0278ff528a55c373b1cf91f8a344c3ffbcdd27233ff9280989729b103fd38115`. Keep this local material out of Git and releases.

## Scope

The test host is Windows 11 Pro x64 build 26300, with a zh-CN locale, the supplied ZIKU.16P font and FFmpeg build 329157f. The Chinese Win16 release has a 284,000-byte EKD2.EXE with SHA-256 `df3961483b8f117fa5827c73f8f11c0672012a1d0b1e8a0a98e1a8eb4e4fc1ab`. The pcrecomp pin is `c67cc094fe8264dc22783282f63ca9be243ff34b`. All player processes use the static translation. The original installation supplied no campaign saves. The tests neither install files nor run the original program.

The [ordinary routes](../tests/survey.py) follow the new game through Bowang, Longzhong and Xinye. The [prepared routes](../tests/chapters.py) use separate points in the campaign. They retain an early party and its flags even in late battles. They establish that the selected scripts, deployments and transitions work with those inputs. They do not establish continuous play through every chapter or every possible party composition.

## Reproducing the survey

Use the full checkout and the original installation with the two movies. Put FFmpeg on PATH. A run that prints a movie skip does not reproduce this survey. Keep the outputs from both builds, including their separate replay directories.

```powershell
.\build.cmd --self-test
if ($LASTEXITCODE) { throw "Self-test failed" }
.\build.cmd ekd2 --game "D:\Games\EKD2" --test
if ($LASTEXITCODE) { throw "Smoke test failed" }
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify --coverage *> .work\ekd2-measured.log
if ($LASTEXITCODE) { throw "Coverage verification failed" }
.\build.cmd ekd2 --game "D:\Games\EKD2" --verify *> .work\ekd2-plain.log
if ($LASTEXITCODE) { throw "Regular verification failed" }
$python = ".work\tools\windows-x86_64\venv\Scripts\python.exe"
& $python -m games.ekd2.tests.parity .work\ekd2-measured.log .work\ekd2-plain.log
if ($LASTEXITCODE) { throw "Different verification results" }
```

## Save evidence

Each replay starts on its own desktop with a fresh data copy. When loading, it carries just one ROUND.E2S. The input selects Load on the title screen, opens the file and confirms the slot. A successful load requires the open dialog and at least three file opens. A separate missing-file control issues one open, leaves the title intact and creates no slot. All prepared descendants stay in the prepared category. No test jumps into guest code, bypasses the loader or changes a running unit.

The first hall round trip compares the restored image and all 20,051 bytes. Talking to the officers and the messenger produces the pre-Bowang save. After the victory the city save must hash to `e19ef4a2cde057e5241d17385bce39ff71c2ac149e97193765af557706960325`. The revision, length and full source digest are checked before preparing variants. The stored fields below use zero-based byte offsets and little-endian words.

| Input | Expected observation |
| --- | --- |
| 99, 100 and 101 gold at 2070, same scroll purchase | New balance and slot 6751 are (99, 255), (0, 0) and (1, 0). The unchanged 500-gold control pays 100 and shows the scroll on reload. |
| Original fan at 6750 and either 13 or 14 copies of the purchased scroll | With one free slot the purchase fills it and leaves 400. At capacity the merchant refuses and the balance stays 500. Both resulting inventories contain exactly 15 items. |
| Short sword in the arms shop | The game warns that Zhuge Liang cannot equip it. Declining retains 500 and an empty slot (255). Accepting leaves 300 and item 48. A fresh load displays the sword. |
| Xinye after deployment | Inspect tactics and items. A player attack and the enemy withdrawal follow the second enemy phase. The no-attack branch reaches the fire event, Zhou Cang, defeat on the seventh enemy phase, the original objective and the reopened field. Both routes wrote the same pre-battle save. |
| Scenario start | Words 0, 2, 4 and 6 select the SNR bank, part, scene and event row. Clear the 34-byte pending command at 784 and set its cursor at 796 to 0xFFFF. The loader at 004:54B2 restores these separately. 004:4CAA selects the matching D and M files. Each replay checks those reads. |
| Epilogue | Use the fresh SNR5 part 2 save with SHA-256 `c3b0f690b281351ff63d64008c1d6b4922724c8a643705f3de2557b106f233af`. Part 3 scenes 0 and 1 exercise the last battle variants. Scenes 2–9 cover the subsequent story sequences, including the save before the ending film. |

### Campaign checkpoints

The [fixture table](../tests/checkpoints.py) records the selection and expected results, without original data. The six SNR banks have 3, 3, 4, 2, 3 and 4 parts. Eighteen non-final parts start at their first event, advance through dialogue and save through menu 40007. The final part starts in combat and has no normal field save command. Its story and ending saves are checked separately.

Fifteen of the eighteen menu saves reproduce exactly on the next save. The prologue (0, 0), the second part of SNR1 (1, 1) and the start of SNR3 (3, 0) change scene records on their first reload. The first two keep the same view. The third changes byte 2223 from 3 to 0 and redraws the hall. Both the first and restored hashes are fixed. Each of these cases requires a third fresh process to reproduce the second file byte for byte. No byte is masked.

The 75 battle inputs include alternate deployments of the same map. Each checks the roster or introduction, objective, map assets and field. Sixteen also advance a turn. Routes include the Red Cliffs fleet, southern campaigns, Jieting, Wuzhang Plains, Chang'an and Luoyang. In Jiangling and Chengdu the player must talk to the right officer before dragging portraits. Other parts start on a selected event row in the same script. No battle result is patched into a running game.

### Controls and limits

- At Xinye, fast clicks occasionally captured different lines of the retreat sequence. Spacing the clicks 540 polls apart lets the test check the explicit defeat message at poll 84560. The separate prepared Xinye input samples the battlefield overview after opening it with menu 40154. This avoids an unstable marching animation frame.
- The About dialog originally blocked the outer replay loop. An input queued behind the menu command now clicks the dialog's real OK control in the nested loop. The test requires the 007:1412 callback, EndDialog(1), restored focus and a subsequent officer-list command. The shutdown test separately cancels and accepts WM_CLOSE without a scripted end.
- The player requests @ND.AVI. On the tested installation only END.AVI exists. The adapter falls back only when the requested file is missing. The control without movies failed to open it and stopped on the guest warning. The real file starts with about 24 seconds of black. Ending checkpoints wait for at least 220 and 260 decoded frames. Both films must show two different, nonempty images. The opening also requires the title after skipping. The ending remains in playback at test end.
- The replay tests mute audio and use synthetic input. No audio CD, physical input, original Windows Help, winevdm comparison, other locale, full movie synchronization or other target was verified. The lack of CD media and the original program's failed movie dialog are separate from the measured gameplay results.

## Compiled entry comparison

The [EKD2 probe](../tests/paths.py) uses the [NE checker](../../civ2/tests/paths.py) with this executable's relocation values and [input overrides](../tests/fixtures.tsv). It rebuilds the relocated image from the checked original and compares it with the generated image. The ordered inventory of emitted labels must match every probe row. The checker dispatches each compiled entry separately and follows its x86 reference in Unicorn from the same registers, flags and memory. A fault, unknown target, timeout or difference stops verification.

Each successful row records the input, instruction count, last address, transfer class and destination, flag mask and result digest. The checker compares the registers, defined flags, memory and return frame, including the guest continuation and stack adjustment. The reference stops at a checked transfer boundary, before calling an external service. In descending order the same 7,001 rows matched. The separate 64 segment 2 instruction vectors contribute no entries.

## Remaining gameplay paths

All addresses below belong to EKD2. The private `groups.csv` lists the direct callers, generated bodies with a matching local label and imported services for each entry. A hit on the containing body does not count as a separate dispatch of a local label. The direct-call scan cannot rule out indirect transfers. No address was declared dead.

| Segment | Representative entries | What the survey established |
| --- | --- | --- |
| 001 | 006D, 043B, 089F | Alternate DOS interrupt paths and fatal startup handling. Launch, missing save, normal save and exit use the installed Windows environment. E2S selection occurs after initialization. A fatal loader or allocation failure cannot serve as a successful playthrough. |
| 002 | 0080, 00F6, 00F7, 00FA | The maximum allocation query uses AH=48h and BX=FFFFh. The Windows startup and the large battle surfaces did not request it. The return helpers include a call from 007:8958, outside the observed path. |
| 003 | 0160, 0190, 01AB | The OR-copy loop takes source and destination strides and tests odd widths. Its direct callers include 007:B1E9, B564 and BFF4. The supported WinG surface, both movie size settings and the map views did not select that transfer. |
| 004 | 0029, 08FC, 4E50, BDE2 | A record index of at least 0x200 takes the 0029 guard. The tested records are valid. The 08FC inventory path includes discarding an item to accept an award. The full shop inventory is rejected before that interaction. No supplied save combines a scripted award, an eligible recipient and a full bag. Script text and application callbacks are selected by the installed data. |
| 005 | 18EF, 1932, 1B20, 7E5E, 8E0A, C0B4, CCAA | Menu loops and cursor operations also occur as local labels in 18FE, 1943 and 1B31. The replays changed menu options and sent function and navigation keys. Later ranges include unsuccessful recovery, confusion, attack and defence modifiers, promotion items and area healing. The early party exposes the basic fire tactic. Changing the scene does not grant advanced skills, supply promotion items or position a wounded ally in range. |
| 006 | 0346, 0354, 0364, B612, C1E8 | The rendering branch tests record byte +0x12 for types 2 and 3 and selects fields from +0x13. The map variants retain the supplied unit resources. The later paths include promotion and conditional unit effects. The sampled enemy phases, direct attack, fire event and defeat did not provide the required unit and event history. |
| 007 | 0C26, 1432, 150A, 1C34, 7194, 7C1A, D03E | CD open returned MCI 266. WinHelp is absent. Omitting the ending file reached the warning at 1C34 and failed that control. The successful dialog calls EndDialog inside 1444, without dispatching 1432. Format parsing and alternate buffer handling depend on the original formats and data sizes. Shutdown has its own process and contributes no gameplay hits. |

The 2,742 gameplay gaps split into 231, 4, 86, 488, 676, 460 and 797 entries in segments 001 through 007 respectively. Of these, 534 have no direct edge from another emitted body. Among the rest, 257 also have a local label in a hit body, 336 have a direct caller in a hit body and 1,615 have only unobserved direct callers. These are disjoint groups in that order. Indirect callers and conditional execution remain possible.

The survey covers menu save points across all six banks. Remaining content-dependent routes would need a different campaign history or resources, including a developed party with advanced tactics and promotion items. There is no ordinary mid-battle save in this release. A later authentic save with those prerequisites would justify reopening the survey. The comparisons cover each remaining entry individually and make no claim about all branches within it.
