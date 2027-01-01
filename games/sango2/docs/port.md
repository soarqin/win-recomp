# Sango II port notes

[Game README](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Input

The checked edition shows V1.05 on the title screen and contains the V1.052 version string. Text embedded in the program uses Big5 (CP950). The supplied menu artwork shows Simplified Chinese. No updater or DirectX installer runs.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Sango2.exe | 692,224 | `8d55b6ba5596e9dc05ebcf72f6569f5ef1477d6e4dc2c8dc599d648c11a3940e` |
| Sango2.PAK | 119,251,613 | `73e3bcfebb1e955ffc3b84a77095f1f1c2a9cdf639b338de79e492f98055b39a` |

The [generator](../generate.py) checks both files and the three movies and requires an i386 PE32. The one guest image maps at 0x400000 and starts at 0x46F6C2. Its 149 imports span ten libraries. The image has code, read-only data, initialized data, zero fill and resources. There are no delay imports, TLS directory or base relocations. Each IAT cell receives its own guest address. The host binds services without loading installation DLLs. Dynamic DLL and symbol lookups can report unavailable services. The port uses a 32-bit guest stack, serialized window callbacks, a separate native stack and a sorted static dispatch table. It never executes original x86 instructions.

### Discovery

The compare at 0x448CD2 occupies seven bytes. An E8 inside its operands at 0x448CD4 was interpreted as a CALL to 0x458CD9. At 0x458CD8 the actual instruction is a three-byte MOV loading [EBP+0x14]. Decoding from its second byte produces two spurious DAA instructions downstream. The generator checks both sites and removes this one mid-instruction catalog address. The lift contains 2,953 bodies and 2,082 dispatchable aliases.

[Generation](../../../common/translate32.py) rejects a changed catalog or a transfer that rediscovers any of those addresses. There are no edits to executable bytes, extra seeds or declared dead entries. The generator binds the original breakpoint at 0x46DD98 to the pinned interrupt hook. A changed breakpoint instruction or emitter pattern fails generation. The lift reported zero errors, missing terminators and unsupported mnemonics. Unobserved indirect targets and unsupported system calls remain possible. Unknown dispatches fail with the guest address.

## Running

Start `Sango2Port.exe` from the [private layout](../README.md#build). The virtual command line is `C:\GAME\Sango2.exe`. The current directory resolves relative to the player executable, with preference for the adjacent `game` subdirectory. Use separate private copies for each game. The loader tries loose files before archive entries, so missing loose files in replay logs are normal. The archive must exist. Reads of the virtual C drive stay in the local data folder. Writes are limited to numbered saves under `SAVES`, temporary archive files and no registry keys. Registry reads use the game defaults. Settings that require registry writes are session-only.

The [host](../../../common/pe32/host.c) uses the original fullscreen render path inside a resizable desktop window. DirectDraw provides a 640 × 480 RGB565 surface, back buffer, lock and flip. The host preserves the aspect ratio and maps client input into guest pixels. Physical monitor modes stay unchanged. The guest requests a 640 × 640 mode during teardown, which the adapter rejects. Both checked paths still reach ExitProcess(0). Unverified features include other display modes, physical input on multiple monitors and operation on other architectures or operating systems.

DirectSound uses local files and the Windows sound device. Replay checks use the no-device path for deterministic simulation and a separate muted device run. Set `WINPORT_NO_AUDIO=1` for silent play. The original movie option is enabled. The legacy Video for Windows backend remains untested. Audio quality, original-program parity and compatibility with saves from other editions have not been established.

### Local movies

The three extensionless files in `Movie/` are Indeo 5 AVI streams, 320 × 240 at 15 fps with signed mono PCM at 22,050 Hz. The generator validates the SHA-256 values in [MOVIES](../generate.py). The tested FFmpeg build is 329157f. Use a trusted `ffmpeg.exe` on PATH or set `WINPORT_FFMPEG` to its absolute path.

| File | Frames | PCM samples | PCM FNV-1a |
| --- | ---: | ---: | --- |
| Start | 1,417 | 2,082,975 | 2E675D68 |
| END | 1,012 | 1,487,625 | 7D5EC035 |
| GAMEOVER | 122 | 179,332 | D2C409DC |

The guest selects the opening at 0x437E33, the ending at 0x435CA7 or defeat at 0x4360D4. All three call 0x4308F8. The static 0x46DED0 loop opens the object through 0x478EB0, gets each frame through 0x478FBE, locks its surface, scales the scanlines through 0x478BB0 and pumps messages. [The adapter](../src/movie.c) implements only the DirectShow object's open, frame and close methods from the checked vtable at 0x47EFB0, plus two movie surface operations. The native player decodes RGB565 through a pipe, submits PCM to waveOut and paces frames against the Windows clock. Interactive tests observed a frame draw in a private desktop before sending Escape or WM_CLOSE. Both processes exited with status zero.

The ordinary skip case verifies the first 185 frames and the transition back to the title. The separate [ending test](../tests/movie.c) uses the original three movie names and checks stack and nonvolatile registers at the two additional calls. Its entire process counts as special. All 2,551 frames were consumed. The test checked all three audio payloads in muted replay, seven screenshots and return to title. It verifies playback independently of the campaign events that normally trigger the endings. The verification-only calls are absent from the regular player. The final clean player, with no decoder override, reproduced all three clips on disposable copies. Its ordinary intro reached the fade at poll 1,800 (B8FF74DD) and stable title at 1,810 (24A4846D). The initial 1,800 comparison against the stable title failed and is retained in .work/v5movies.log. The corrected two-checkpoint run and both campaign endings are in .work/v5production.log.

## Coverage

**Coverage status is Complete.** Windows 11 x64, build 10.0.26300, 2027-01-01. The pinned pcrecomp revision is `c67cc094fe8264dc22783282f63ca9be243ff34b`.

| Measurement | Gameplay | Special hits | Compared | All tests | Untested |
| --- | ---: | ---: | ---: | ---: | ---: |
| First two replays | 1,040 / 5,035 (20.66%) | 0 | 4,982 | 4,986 / 5,035 (99.03%) | 49 |
| Expanded suite | 1,084 / 5,035 (21.53%) | 0 | 5,000 | 5,003 / 5,035 (99.36%) | 32 |
| Combat and movies | 1,582 / 5,035 (31.42%) | 658 | 5,015 | 5,018 / 5,035 (99.66%) | 17 |
| Battle through 191 | 1,650 / 5,035 (32.77%) | 676 | 5,016 | 5,035 / 5,035 (100%) | 0 |
| Councils and endings | 1,745 / 5,035 (34.66%) | 676 | 5,016 | 5,035 / 5,035 (100%) | 0 |
| Field orders | 1,792 / 5,035 (35.59%) | 676 | 5,016 | 5,035 / 5,035 (100%) | 0 |

The first measurement is `.work/sango2/coverage-dbhk3hab/`. The expanded suite is `.work/sango2/coverage-wj1qx50f/`. The initial combat measurement is `.work/sango2/coverage-gzj9jukz/`. The first full union is `.work/sango2/coverage-dodwq5r0/`. The council and ending measurement is `.work/sango2/coverage-97f6n16s/`. Keep `blocks.txt`, the run bitmaps and scripts, `summary.csv`, `untested.txt`, `uncovered.md`, `probes.tsv` and the corresponding run directories private. The earlier coverage-zwjvvc18 run kept the original no-movie command line. Enabling movies and using a second Escape tap changed the replay timeline, saves and frame hashes. The fixtures below use the new timeline.

The final baseline is `.work/sango2/coverage-pm__nr2q/`. The 1,781 ordinary entries and 1,098 prepared hits overlap. Prepared saves add 11, the two special runs add 16 and the comparisons add 3,227. The union equals every key in the ordered inventory. Both excluded and untested files are empty. The last batch added 47 gameplay entries with no change to inventory or comparison results.

### Save evidence

There were no player saves in the supplied directory. [New game](../tests/smoke.py), [combat](../tests/verify.py) and the [survey](../tests/survey.py) use fresh processes and the original serializer. The title reads slot one through the load menu at poll 631. The 185 and 190 campaigns each write a byte-identical second slot at 994 and advance from January to February.

| Campaign | Bytes per slot | SHA-256 of both saves |
| --- | ---: | --- |
| He Jin, 185 | 209,584 | `494224fbb10148a9b290c8167e8706509faca6cb5133428f5af97d429f53a7b2` |
| Cao Cao, 190 | 209,584 | `c785be144c54738f478b8fafd7f5a7aea000a7d197dbfbd268378bb16a78168d` |

All five scenario rows were selected. The 201, 209 and 220 campaigns also reload the second slot and write an identical third slot. On the first reload the 201 save changes five bytes in two little-endian fields, 2 to −1 at 0x8316 and 33 to 32 at 0x845E. In 209 two fields change to −1, 37 at 0x18F8 and 6 at 0x85DE. In 220 there is no delta. The check compares the entire file against the expected bytes after these precise changes. Compatibility with original executable saves has not been independently verified.

In Cao Cao's 190 campaign, search consumes an officer action at 0x24462. Development adds 6,674 population and 41 defense at 0x72E4 and 0x72E8. Separate loads reproduce the changed saves in slot three. The army branch selects three officers, marches, issues a battlefield order, checks a skill animation and withdraws. Continuing to the next council changes the year at 0x58 to 191 and the inspected troop count from 80 to 70. Slot two written at poll 13,304 and the next process's slot three both hash to `e78411578463186512b929a236a6b72c6d4c67020115101eaa4df9dce89f0f09`. The alternative skill command adds 33 entries unique to that run.

[Prepared copies](../../sango1/tests/saves.py) require the exact 190 save, revision and table layout. City and officer chains are checked before and after a transfer, including membership, bounds, duplicate links and cycles. The tests update the header totals. Two and one remaining rivals leave 58 and 59 cities. Both controls continue on the map. With 60 cities and 117 officers the guest selects END at poll 2,822 and consumes all 1,012 frames before credits. With no holdings it selects GAMEOVER at 1,124 and consumes all 122 frames before restarting the intro. The ending scripts use ordinary menu loads with no extra calls. These tests model the deciding turn of a campaign. No claim is made of a complete conquest starting from 185. Changing only the year and its display string to 279, 280 or 281 leaves play active through July in each case.

### Gameplay gaps

The private `survey.tsv` enumerates all 3,243 remaining gameplay entries with owner, catalog kind, direct callers and test source. The partition below separates catalog aliases and the 16 special arms first, then groups remaining addresses by increasing VA. A catalog start may itself share a compiled body. Direct edges identify candidate callers, including calls on branches that did not execute. Missing edges alone cannot rule out indirect entry.

| Group | Count | Representative evidence and controls |
| --- | ---: | --- |
| Catalog aliases with played owner | 1,242 | 0x4010E5 belongs to 0x4010C6. Entering the owner does not dispatch the interior label. No direct callers for the residual labels appear in the catalog. |
| Other catalog aliases | 624 | 0x401412 belongs to 0x4012CD. The same direct-edge check is empty. Each probe dispatches the actual alias. |
| Below 0x40C000 | 101 | 0x408818 and 0x408865 announce new unit commands or skills. 0x4088FA ran, but the two sides of the duel and the next council did not supply these unlocks. Different rulers, ranks and general lists also leave sort helpers such as 0x40748E unused. |
| Below 0x420000 | 153 | Friendly and enemy stacks, right-click cancel, army adviser, destination, stationing and the Space menu were tried. At 0x4134CD abandonment requires emptying a city. Selecting all eight rows accepted five and left three in the governor list. The tested stacks carry no prisoners for 0x41960E. |
| Below 0x434000 | 137 | Reward, search, development, equipment, reports and auto administration exercised the available officers. 0x424244 requires a loyalty change through 0x4242EE. The opening selection did not obtain it. 0x43028A references DEMO.INI. Waiting 3,670 polls instead replayed the opening. |
| Below 0x448000 | 130 | 0x43C925 depends on the effect record at +0x40. The MAGIC/039 trace and manual skill branch left that variant unused. The alternate soldier win/loss helper 0x439F32 has no cataloged direct caller. The year and conquest controls do not select combat effects. |
| Below 0x450000 | 158 | 0x44A79A uses the formation row. 0x44EDF7, 0x44EEBD and 0x44EFAF need a captured officer. The duel, withdrawal, recruitment, reorganization and end conditions yield no captive record that can be carried through the council serializer. |
| Below 0x46E000 | 282 | 0x453F22, 0x454022 and 0x454322 involve MCI, drive selection and hardware volume. Local media, muted and device audio, setting changes, Escape and resizing leave the selected backends unchanged. The 0x46DD98 diagnostic requires an error. |
| Remaining starts | 400 | 0x47479E and 0x47D920 belong to runtime paths. Normal load, allocation, time and formatting succeed without requesting these operand, error or stack cases. |
| Special-only | 16 | 0x4766AA through 0x476AD1 are the 16 selected interrupt arms described below. |

No further reproducible menu route to these groups was found in the retained scenarios. There are no dead-code claims. A save with a pending capture or a known unlock, a new dispatch target, a different edition or a changed inventory requires reopening this survey.

### Comparison and repeatability

[Compiled probes](../../../common/tests/pe_entries.py) check 5,016 independently dispatched entries including 2,082 aliases. Each [fixture](../tests/fixtures.tsv) runs on the actual lift and the x86 reference through the first call, return, external transfer or recognized interrupt. Checks cover transfer, integer registers, defined flags, x87 values, stack and touched memory. At 0x46DD98 both sides observe INT3 and the same resume PC. [Static interrupt inspection](../../../common/tests/pe_traps.py) earns no hits.

[The division test](../tests/division.c) validates the selector at 0x476697 and original table at 0x4A582E. The verification-only handler consumes INT 6 at the expected PC after dispatching each listed arm, checks status, registers, scratch space, flags and return stack, and restores the caller. The x86 reference rejects these encodings. They have no comparison credit. The player does not install the test handler.

At 0x47479E the default empty TOP=0 control differs in EDX and the saved x87 status. The retained TOP=2 case reaches physical TOP=0 after two pushes and agrees. The alternate input remains a known discrepancy. A successful entry comparison covers only its recorded boundary.

[The audit](../../../common/tests/pe_parity.py) matched 59 cases, 240 images, 68 save files across replay directories, normalized traces, scripts and 5,016 comparison rows without counters. It recomputes hit maps and group contributions. Logs are `.work/v5cov2.log`, `.work/v5reg2.log` and `.work/v5audit2.log`. The retained set includes both builds, replay evidence and a 1,080-file SHA-256 ledger. The missing-archive control in `missing-popti5kp` exited 42 before guest entry. The clean player smoke run reached the first save. Other operating systems, architectures, physical multi-monitor input and audio quality remain untested.

The private-desktop check used a separate, non-replay process and synthetic Windows messages. It moved the frame to a negative x coordinate, resized the 960 × 720 client to 826 × 632, exercised Escape, a modifier chord and focus loss, then posted WM_CLOSE. The window disappeared with status zero. These checks are outside the coverage figures.

### Reproduction

```powershell
.\build.cmd --self-test
.\build.cmd sango2 --game "D:\Games\Sango2" --test
.\build.cmd sango2 --game "D:\Games\Sango2" --verify --coverage *> .work\v5cov5.log
.\build.cmd sango2 --game "D:\Games\Sango2" --verify *> .work\v5reg2.log
& .work\tools\windows-x86_64\venv\Scripts\python.exe -m common.tests.pe_parity .work\v5cov5.log .work\v5reg2.log
```

Check each exit status before continuing. Replay events use guest message polls. The replay clock advances ten milliseconds per time query. Run the audit on the same host and preserve both logs.

### pcrecomp review

Reviewed after retaining the matching baseline on Windows x64. The complete [generator](../generate.py) checks the image, vtable and media, drops the demonstrated operand match and supplies no seeds. The shared [builder](../../../common/translate32.py) calls the pinned disassembler and drive32.lift_image, emits the sorted table and records alias entry via g_alias_entry. The host uses the existing import, manual and binary lookup interfaces in runtime/recomp32/recomp_types.h. No CPU arithmetic replacement, lifted switch rewrite, new dispatch target, stack inference or general callback rule was needed.

The three thiscall overrides at 0x47C8FA, 0x47CF5A and 0x47C99A and the two stdcall surface methods belong to the [movie adapter](../src/movie.c). They implement this edition's verified DirectShow contract. The division selector test is absent from the clean player. The [Swordman generator](../../swordman/generate.py) uses the same PE translation interface with its own local-data patches. Its 3,734 reference rows still match byte for byte.

The only emitted body edit is the checked INT3 at 0x46DD98. A synthetic run of pinned tools/lift/lift32.py emitted return for CC, RECOMP_TRAP with status 0xC0000005 for CD 06 and neither for NOP. The emitter also uses CC for padding termination. Keep the site list in this port and the guarded binding in common/pe32.py. An unconditional emitter change lacks evidence for padding and unhandled traps. The independent FNSTSW AX sample confirmed condition bits without physical TOP. General TOP tracking belongs in pcrecomp and would require testing its full x87 stack and consumers. No local CPU workaround or pin change was made. The 47 host tests and toolchain tests passed.
