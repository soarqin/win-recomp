# Sango port notes

[Game README](../README.md) · [Changes](../CHANGELOG.md) · [Windows Ports](../../../README.md)

## Input

The checked edition shows V1.3. Text embedded in the program uses Big5 (CP950). The supplied menu artwork shows Simplified Chinese. No updater or DirectX installer runs.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| Sango.exe | 638,976 | `93e50ab1481e852ef822538c5df6e4ac1ed0d33fa520431d8e14bab705e824ef` |
| Sango.PAK | 41,960,949 | `bdac50c3a6b3331601d0927e703a618d385572262dfe20edb65b59b140f4b644` |

The [generator](../generate.py) checks both files and requires an i386 PE32. The one guest image maps at 0x400000 and starts at 0x45EC0A. Its 115 imports span six libraries. The image has code, read-only data, initialized data, zero fill and resources. There are no delay imports, TLS directory or base relocations. Each IAT cell receives its own guest address. The host binds services without loading installation DLLs. Dynamic DLL and symbol lookups can report unavailable services. The port uses a 32-bit guest stack, serialized window callbacks, a separate native stack and a sorted static dispatch table. It never executes original x86 instructions.

### Discovery

The scanner treats pointers to inline diagnostic text as code. At each of the 15 addresses in `MESSAGES`, the immediately preceding 21 bytes push that exact pointer, call the formatter at 0x438050, clean its arguments, restore six registers and jump over the entire NUL-terminated message. The generator checks the instruction sequence and length. In particular, 0x4461D3 jumps to 0x4461EB over 0x4461D5. The apparent INSB at 0x4461E7 lies in this string. False branches also reach 0x44624D and 0x44680C inside adjacent messages. The input filter removes these 17 data addresses from the discovery catalog, leaving 4,081 candidates in the first measurement.

Two more false matches became clear during the entry survey. The only apparent branch to 0x446C17 starts at 0x446BB4 in the message at 0x446BAB. The destination is the last operand byte of PUSH 0x446C28 at 0x446C13, before a CALL at 0x446C18. The address at 0x448435 is the three-byte NUL-terminated format string `%d`. The instruction at 0x44841E supplies this address to the formatter at 0x45DC7E. JMP at 0x448433 skips the string to 0x448438. The generator checks both sequences. The inventory delta against coverage-11hvqaqn consists of just these two addresses. No guest instruction was changed. The current table has 2,406 bodies and 1,673 dispatchable aliases.

[Generation](../../../common/translate32.py) rejects a changed catalog or a transfer that rediscovers any of those addresses. There are no edits to executable bytes, extra seeds or declared dead entries. The generator binds the 17 original diagnostic breakpoints to the pinned interrupt hook. A changed breakpoint instruction or emitter pattern fails generation. The lift reported zero errors, missing terminators and unsupported mnemonics. Unobserved indirect targets and unsupported system calls remain possible. Unknown dispatches fail with the guest address.

## Running

Start `Sango1Port.exe` from the [private layout](../README.md#build). The virtual command line is `C:\GAME\Sango.exe`. The current directory resolves relative to the player executable, with preference for the adjacent `game` subdirectory. Use separate private copies for each game. The loader tries loose files before archive entries, so missing loose files in replay logs are normal. The archive must exist. Reads of the virtual C drive stay in the local data folder. Writes are limited to numbered saves under `SAVES`, temporary archive files and the local ODINSAN.DAT configuration. GetWindowsDirectoryA resolves to the private folder.

The [host](../../../common/pe32/host.c) uses the original fullscreen render path inside a resizable desktop window. DirectDraw provides a 640 × 480 RGB565 surface, back buffer, lock and flip. The host preserves the aspect ratio and maps client input into guest pixels. Physical monitor modes stay unchanged. The guest requests a 640 × 640 mode during teardown, which the adapter rejects. Both checked paths still reach ExitProcess(0). Unverified features include other display modes, physical input on multiple monitors and operation on other architectures or operating systems.

DirectSound uses local files and the Windows sound device. Replay checks use the no-device path for deterministic simulation and a separate muted device run. Set `WINPORT_NO_AUDIO=1` for silent play. The static guest plays MOVIE/START.ANI with START.SND. Escape skips the movie. Closing the native window posts WM_CLOSE and supplies an Escape tap if the guest keeps pumping movie input. Audio quality, original-program parity and compatibility with saves from other editions have not been established.

## Coverage

**Coverage status is Complete.** Windows 11 x64, build 10.0.26300, 2027-01-01. The pinned pcrecomp revision is `c67cc094fe8264dc22783282f63ca9be243ff34b`.

| Measurement | Gameplay | Special hits | Compared | All tests | Untested |
| --- | ---: | ---: | ---: | ---: | ---: |
| First two replays | 934 / 4,081 (22.89%) | 0 | 4,033 | 4,036 / 4,081 (98.90%) | 45 |
| Expanded suite | 1,012 / 4,081 (24.80%) | 0 | 4,053 | 4,056 / 4,081 (99.39%) | 25 |
| Combat | 1,466 / 4,079 (35.94%) | 0 | 4,069 | 4,072 / 4,079 (99.83%) | 7 |
| Battle through 191 | 1,506 / 4,079 (36.92%) | 0 | 4,076 | 4,079 / 4,079 (100%) | 0 |
| Councils and endings | 1,582 / 4,079 (38.78%) | 0 | 4,076 | 4,079 / 4,079 (100%) | 0 |
| Field orders | 1,618 / 4,079 (39.67%) | 0 | 4,076 | 4,079 / 4,079 (100%) | 0 |

The first measurement is `.work/sango1/coverage-irjuy48x/`. The expanded suite is `.work/sango1/coverage-11hvqaqn/`. The initial combat measurement is `.work/sango1/coverage-wtluurrk/`. The first full union is `.work/sango1/coverage-kozt2p1x/`. The council and ending measurement is `.work/sango1/coverage-it8l03qp/`. Keep `blocks.txt`, the run bitmaps and scripts, `summary.csv`, `untested.txt`, `uncovered.md`, `probes.tsv` and the corresponding run directories private. The initial movie check at poll 200 caught a seven-level fade. The accepted check uses the visible riders at poll 700 and the subsequent menu.

The final baseline is `.work/sango1/coverage-9mi5bwrd/`. Ordinary runs hit 1,610 entries. The 927 hits from prepared saves add eight. Independent comparisons add 2,461, with no special calls. Every eligible key is covered. The excluded and untested files are empty. The last batch added 36 gameplay entries and preserved both the ordered inventory and the comparison results.

### Save evidence

There were no player saves in the supplied installation. [New game](../tests/smoke.py), [combat](../tests/verify.py) and the [survey](../tests/survey.py) start in fresh processes. Both rulers save at the council, load slot one at poll 564, write a byte-identical second slot at 954 and advance from January to February.

| Campaign | Bytes per slot | SHA-256 of both saves |
| --- | ---: | --- |
| Cao Cao, 190 | 98,448 | `a108e5c65b8a7e2dbc77c8c49b198e1f64f44b89e31f07fda964fae45b76181f` |
| Liu Bei, 190 | 98,448 | `540e62db8912be19471058034cb4fbc1f3e0e19555be3c9ac19393fb6ed9e46b` |

The search in Cao Cao's council recruits a ninth officer. Building walls adds 45 defense at 0x32B0. Development adds 11,037 population at 0x32AC. Each changed save is loaded into a new process through the menu and reproduced in slot three. The campaign scrolls to Chenliu, selects three officers and marches. The skill route reaches the M012 effects and adds 20 unique entries. The other route continues from a mounted duel through withdrawal and the next annual council. The year at 0x58 changes to 191 and the selected officer's health drops from 86 to 66. Slot two written at poll 15,804 and slot three after reload both have SHA-256 `109ed48fc5646df2c80d5fdc01b86a2628c0d3266580050f3699ab44abeb75c9`.

[Prepared copies](../tests/saves.py) start from the original serializer's exact 190 slot. The helper checks the digest, version, ownership fields, three record layouts and all ruler lists before moving cities and officers. It checks membership, bounds, cycles and duplicate links again and updates the displayed totals. Keeping one or two opponents leaves 47 or 46 cities and the field remains active. Owning all 48 available cities with 102 officers reaches 0x433790, opens END.ANI and END.WAV at poll 1,314 and reaches the staff roll. With no holdings the guest reaches 0x4339E1 and restarts the opening. These are deciding-turn simulations through the menu, without live writes or direct calls. They do not establish a full unassisted conquest.

A separate control changes only the year and its slot label. The comparisons at 0x41741F and 0x417444 check year 280 and the month. At 279 the map reaches August. At 280 and 281 the historical unification prompt appears, with the same image hash A3111371. The 280/281 group uniquely hits 0x42C8F7. None of these saves came from another game revision.

### Gameplay gaps

The retained `survey.tsv` records the 2,461 remaining gameplay entries, compiled owners, direct edges and test source. The partition below separates discovery aliases first, then groups remaining addresses in ascending order. Catalog starts can themselves share a compiled body. Static call edges identify potential callers. They cannot prove that a specific branch ran or exclude indirect transfer.

| Group | Count | Representative evidence and controls |
| --- | ---: | --- |
| Catalog aliases with played owner | 1,090 | 0x4010E5 shares 0x4010C6. Entering the owner does not dispatch that interior VA. The catalog has no direct caller to these remaining labels. |
| Other catalog aliases | 389 | 0x406F46 shares 0x406F2D. These also lack cataloged direct callers. All require independent alias dispatch for comparison. |
| Below 0x40C000 | 65 | 0x4082F8 and 0x408345 report new unit abilities and skills. Their caller 0x408392 ran. Neither the 190 choices, the new recruit, combat nor the 191 roster provided the corresponding unlock. |
| Below 0x41C000 | 129 | Field orders cover own and enemy forces, gold, changes of destination, stationing, troop types and the Space menu. The full roster attempt accepted five officers and left three in the governor list, short of the abandonment prompt at 0x410480. The party has no prisoners for 0x41068F. The governor action at 0x412057 is disabled at the ruler's city. |
| Below 0x42C000 | 81 | 0x41F4E3 and 0x420905 refer to specific D1 and D17 panels. Officer, equipment, reward, search, map and rank selections did not open those variants. 0x428543 refers to DEMO.INI. The 3,670-poll idle control stayed at the title. |
| Below 0x444000 | 200 | 0x434E2D refers to bandits. The two rulers, three calendar controls, victory and defeat did not supply that event. 0x437D8D and 0x438050 are guest screenshot and debug-output helpers. Host replay captures do not enter them. |
| Below 0x448000 | 66 | 0x444845 and 0x444F08 reference a D9 variant and formation row selection. Skill, duel, post-battle and withdrawal menus did not offer those layouts. Diagnostic labels include a script breakpoint at 0x446BC1. A valid council save does not request a script error. |
| Below 0x45DC00 | 242 | 0x44B892 and 0x44BC92 involve MCI and auxiliary mixer volume. The local archive, movie files, device and muted runs and audio settings use the current backend. Resizing the desktop does not select another guest pixel depth. |
| Remaining starts | 199 | Runtime helpers including 0x45DD0E and 0x466AF4 have operand, formatting, allocation and error preconditions outside the tested input and successful file operations. A failing startup is excluded from play evidence. |

No additional reproducible menu path to these groups was found in the retained states. None is declared dead. Reopen the survey for a new target, a different edition or inventory, or a suitable late-game save such as one with prisoners or a pending officer unlock.

### Comparison and repeatability

The [compiled probe](../../../common/tests/pe_probe.c) dispatches each of the 4,076 [fixtures](../tests/fixtures.tsv) separately, including 1,673 aliases. The [checker](../../../common/tests/pe_entries.py) compares the guest PC, registers, defined flags, x87 state, stack and touched memory up to a call, return, external transfer or recognized breakpoint. Matching a boundary does not establish correctness of every later instruction.

The last seven inputs start at 0x44611B, 0x44613F, 0x4461EB, 0x44625C, 0x446877, 0x446B29 and 0x446BC1. The first two converge on 0x446146. The other sites are 0x4461F7, 0x446261, 0x44688E, 0x446B2E and 0x446BC1. The reference accepts only the expected INT3 with its post-instruction PC. The compiled side must report the breakpoint and matching state. [Static inspection](../../../common/tests/pe_traps.py) supplies a separate path report and earns no credit.

[The audit](../../../common/tests/pe_parity.py) matched 43 cases, 183 checkpoint images, 51 save files across the replay directories, normalized logs, scripts and all 4,076 comparisons without counters. It also checks the bitmaps, run groups and exact union. The logs are `.work/v5cov1.log`, `.work/v5reg1.log` and `.work/v5audit1.log`. The retained set includes both builds and a 918-file SHA-256 ledger. The missing-archive control in `missing-wspef6yc` exited 42 before the CRT ran. Original executable parity, other operating systems, architectures and physical multi-monitor input remain untested.

The private-desktop check used a separate, non-replay process and synthetic Windows messages. It moved the frame to a negative x coordinate, resized the 960 × 720 client to 826 × 632, exercised Escape, a modifier chord and focus loss, then posted WM_CLOSE. The window disappeared with status zero. A separate close during the opening reached 0x4288F3 and also exited normally. These checks are outside the coverage figures.

### Reproduction

```powershell
.\build.cmd --self-test
.\build.cmd sango1 --game "D:\Games\Sango1" --test
.\build.cmd sango1 --game "D:\Games\Sango1" --verify --coverage *> .work\v5cov1.log
.\build.cmd sango1 --game "D:\Games\Sango1" --verify *> .work\v5reg1.log
& .work\tools\windows-x86_64\venv\Scripts\python.exe -m common.tests.pe_parity .work\v5cov1.log .work\v5reg1.log
```

Check each exit status before continuing. Replay events use guest message polls. The replay clock advances ten milliseconds per time query. Run the audit on the same host and preserve both logs.

### pcrecomp review

Reviewed the complete [generator](../generate.py), [PE lift](../../../common/pe32.py), [table emission](../../../common/translate32.py), host and probes after retaining the Windows baseline. The 15 inline diagnostics, two interior targets and two other non-code candidates depend on the exact PUSH, CALL, cleanup, jump and string layout. They are revision facts. The disassembler catalog check and rejection of rediscovery are shared builder policy. No seed, jump-table edit, x86 arithmetic helper, calling convention inference or dispatcher extension was required. Pinned drive32.lift_image handles discovered tables. The host supplies sorted lookup, explicit guest arguments, sentinel return and checked callback stack cleanup using the existing runtime/recomp32/recomp_types.h API.

The only body rewrite binds 17 checked CC locations to the existing RECOMP_TRAP hook and retains a terminating return. A synthetic pinned lift of CC, CD 06 and NOP produced a terminating return, an interrupt hook and a no-op respectively. The emitter also relies on CC to stop padding fallthrough. The positive marker test and changed-byte, absent, altered and duplicate marker controls support an explicit site policy. They do not justify globally changing interrupt or padding semantics. Keep the binding shared between the two PE ports here and site selection local.

The [Swordman port](../../swordman/generate.py) uses the same lift with its own local-media decisions. Its 3,734 comparison rows matched the earlier baseline after extracting the shared test probe. Sango's numbered saves and music formatter stay local. No toolchain extraction or pin change was warranted. All 47 host tests and the toolchain checks passed. The clean player smoke run reproduced the first Cao Cao save.
